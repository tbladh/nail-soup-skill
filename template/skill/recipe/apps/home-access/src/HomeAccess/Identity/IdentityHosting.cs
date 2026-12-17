using System.Security.Claims;
using HomeAccess.Persistence;
using Microsoft.AspNetCore.DataProtection;
using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;

namespace HomeAccess.Identity;

public sealed record IdentitySettings(string DataDirectory, Uri Origin)
{
    public bool Enrollment { get; init; }
    public bool SsoEnabled { get; init; }
    public bool ProxyHosted => Enrollment || SsoEnabled;
    public string? AgentSubject { get; init; }
    public DateTimeOffset? AgentExpiresAt { get; init; }
    public bool IsAgent(string subject) => subject == AgentSubject;
    public bool IsAgent(AccessUser user) => user.AccountKind == "agent" || IsAgent(user.Id);
    public DateTimeOffset? LeaseEnd(AccessUser user) => user.LeaseExpiresAt ?? (IsAgent(user) ? AgentExpiresAt : null);
    public bool IsActive(AccessUser user) => user.Enabled && (LeaseEnd(user) is not { } end || end > DateTimeOffset.UtcNow) &&
        (!IsAgent(user) || LeaseEnd(user) is not null);
    public async Task<bool> IsActiveAsync(AccessUser user, UserManager<AccessUser> users)
    {
        if (!IsActive(user)) return false;
        var claims = await users.GetClaimsAsync(user);
        var markedAgent = claims.Any(c => c.Type == "ha:kind" && c.Value == "agent");
        if (!markedAgent) return !IsAgent(user);
        var deadlines = claims.Where(c => c.Type == "ha:expires").ToArray();
        return IsAgent(user) && deadlines.Length == 1 && DateTimeOffset.TryParse(deadlines[0].Value,
            System.Globalization.CultureInfo.InvariantCulture, System.Globalization.DateTimeStyles.RoundtripKind, out var deadline) &&
            deadline == LeaseEnd(user) && deadline > DateTimeOffset.UtcNow;
    }
    public TimeSpan BoundLifetime(AccessUser user, TimeSpan normal) => LeaseEnd(user) is not { } end ? normal :
        TimeSpan.FromTicks(Math.Max(0, Math.Min(normal.Ticks, (end - DateTimeOffset.UtcNow).Ticks)));
    public string[] TrustedProxyNetworks { get; init; } = [];
    public static IdentitySettings? Read(IConfiguration config)
    {
        if (!config.GetValue<bool>("HomeAccess:IdentityEnabled")) return null;
        var directory = config["HomeAccess:DataDirectory"];
        if (string.IsNullOrWhiteSpace(directory) || !Path.IsPathFullyQualified(directory))
            throw new InvalidOperationException("HomeAccess:DataDirectory must be an explicit absolute protected directory.");
        if (!Uri.TryCreate(config["HomeAccess:PublicOrigin"], UriKind.Absolute, out var origin) ||
            origin.Scheme != "https" || origin.AbsolutePath != "/" || origin.Query.Length != 0 ||
            origin.Fragment.Length != 0 || origin.UserInfo.Length != 0)
            throw new InvalidOperationException("HomeAccess:PublicOrigin must be an explicit HTTPS origin.");
        var stage = config["HomeAccess:Stage"] ?? "LocalDevelopment";
        if (stage is not ("LocalDevelopment" or "Enrollment" or "Identity"))
            throw new InvalidOperationException("Unsupported deployment stage; general SSO activation is not qualified.");
        var networks = (config["HomeAccess:TrustedProxyNetworks"] ?? "").Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        if (stage != "LocalDevelopment" && (networks.Length == 0 || networks.Any(x => !System.Net.IPNetwork.TryParse(x, out var network) || network.PrefixLength == 0)))
            throw new InvalidOperationException("Enrollment requires explicit trusted proxy networks, never a default route.");
        var agent = config["HomeAccess:AgentSubject"];
        DateTimeOffset? expires = null;
        if (agent is not null || config["HomeAccess:AgentExpiresAt"] is not null)
        {
            if (!Guid.TryParseExact(agent, "D", out _) || !DateTimeOffset.TryParse(config["HomeAccess:AgentExpiresAt"],
                System.Globalization.CultureInfo.InvariantCulture, System.Globalization.DateTimeStyles.RoundtripKind, out var deadline))
                throw new InvalidOperationException("An agent subject requires its explicit absolute expiry.");
            expires = deadline.ToUniversalTime();
        }
        return new(Path.GetFullPath(directory), origin) { Enrollment = stage == "Enrollment", SsoEnabled = stage == "Identity", TrustedProxyNetworks = networks,
            AgentSubject = agent, AgentExpiresAt = expires };
    }
}

public static class IdentityHosting
{
    public static void AddAccessIdentity(this WebApplicationBuilder builder, IdentitySettings settings)
    {
        builder.Services.AddSingleton(settings);
        builder.Configuration["AllowedHosts"] = settings.Origin.Host;
        builder.Services.AddDbContext<AccessDbContext>(options =>
        {
            options.UseSqlite(new Microsoft.Data.Sqlite.SqliteConnectionStringBuilder {
                DataSource = Path.Combine(settings.DataDirectory, "identity.sqlite3"), ForeignKeys = true }.ToString());
            options.UseOpenIddict();
        });
        builder.Services.AddIdentity<AccessUser, IdentityRole>(options =>
        {
            options.Stores.SchemaVersion = IdentitySchemaVersions.Version3;
            options.Password.RequiredLength = 16;
            options.Password.RequireNonAlphanumeric = false;
            options.Password.RequireDigit = false;
            options.Password.RequireUppercase = false;
            options.Password.RequireLowercase = false;
            options.Lockout.MaxFailedAccessAttempts = 5;
            options.Lockout.DefaultLockoutTimeSpan = TimeSpan.FromMinutes(15);
        }).AddEntityFrameworkStores<AccessDbContext>().AddDefaultTokenProviders();
        builder.Services.Configure<IdentityPasskeyOptions>(options =>
        {
            options.ServerDomain = settings.Origin.Host;
            options.UserVerificationRequirement = "required";
            options.ValidateOrigin = context => ValueTask.FromResult(!context.CrossOrigin &&
                string.Equals(context.Origin, settings.Origin.GetLeftPart(UriPartial.Authority), StringComparison.Ordinal));
        });
        builder.Services.ConfigureApplicationCookie(options =>
        {
            options.Cookie.Name = "__Host-HomeAccess";
            options.Cookie.SecurePolicy = CookieSecurePolicy.Always;
            options.Cookie.HttpOnly = true;
            options.Cookie.SameSite = SameSiteMode.Lax;
            options.ExpireTimeSpan = TimeSpan.FromHours(4);
            options.SlidingExpiration = false;
            options.Events.OnRedirectToLogin = context => { context.Response.StatusCode = 401; return Task.CompletedTask; };
            options.Events.OnRedirectToAccessDenied = context => { context.Response.StatusCode = 403; return Task.CompletedTask; };
            options.Events.OnValidatePrincipal = async context =>
            {
                var users = context.HttpContext.RequestServices.GetRequiredService<UserManager<AccessUser>>();
                var user = await users.GetUserAsync(context.Principal!);
                var stamp = context.Principal!.FindFirstValue("AspNet.Identity.SecurityStamp");
                if (user is null || !await settings.IsActiveAsync(user,users) || await users.IsLockedOutAsync(user) ||
                    stamp != await users.GetSecurityStampAsync(user)) context.RejectPrincipal();
            };
        });
        builder.Services.AddAuthorization();
        builder.Services.AddAntiforgery(options =>
        {
            options.HeaderName = "X-CSRF-TOKEN";
            options.Cookie.Name = "__Host-HomeAccess.Antiforgery";
            options.Cookie.SecurePolicy = CookieSecurePolicy.Always;
        });
        // Identity state and these keys must both be in the independent recovery package.
        builder.Services.AddDataProtection().SetApplicationName("HomeAccess")
            .PersistKeysToFileSystem(new DirectoryInfo(Path.Combine(settings.DataDirectory, "session-keys")))
            .ProtectKeysWithCertificate(PrivateState.LoadKey(settings, "encryption"));
        builder.Services.AddScoped<AccountProvisioner>();
        builder.Services.AddScoped<IdentitySessions>();
        builder.Services.AddScoped<ClientRegistration>();
        builder.Services.AddOpenIddict().AddCore(options => options.UseEntityFrameworkCore().UseDbContext<AccessDbContext>());
    }
}
