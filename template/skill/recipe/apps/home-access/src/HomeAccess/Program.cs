using HomeAccess.Identity;
using HomeAccess.Persistence;
using HomeAccess.Vault;
using Microsoft.AspNetCore.Antiforgery;
using Microsoft.AspNetCore.RateLimiting;
using Microsoft.EntityFrameworkCore;
using System.Threading.RateLimiting;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.ConfigureKestrel(options => options.Limits.MaxRequestBodySize = 64 * 1024);
builder.Services.Configure<Microsoft.AspNetCore.Http.Features.FormOptions>(options => options.ValueLengthLimit = 3 * 1024 * 1024);
builder.Logging.AddJsonConsole(options =>
{
    options.TimestampFormat = "yyyy-MM-dd'T'HH:mm:ss.fff'Z'";
    options.UseUtcTimestamp = true;
    options.IncludeScopes = true;
});
builder.Configuration["Logging:LogLevel:OpenIddict"] = "Warning";
builder.Configuration["Logging:LogLevel:Microsoft.EntityFrameworkCore"] = "Warning";
if (string.IsNullOrEmpty(builder.Configuration[WebHostDefaults.ServerUrlsKey]))
{
    builder.WebHost.UseUrls("http://127.0.0.1:5187");
}
var identity = IdentitySettings.Read(builder.Configuration);
var vaultEnabled = identity is not null && !identity.Enrollment && builder.Configuration.GetValue<bool>("HomeAccess:VaultEnabled");
if (identity is not null)
{
    var urls = builder.Configuration[WebHostDefaults.ServerUrlsKey] ?? "http://127.0.0.1:5187";
    if (!identity.ProxyHosted && (builder.Configuration.GetSection("Kestrel:Endpoints").Exists() || urls.Split(';').Any(value =>
        !Uri.TryCreate(value, UriKind.Absolute, out var address) ||
        !(address.Host.Equals("localhost", StringComparison.OrdinalIgnoreCase) ||
          (System.Net.IPAddress.TryParse(address.Host, out var ip) && System.Net.IPAddress.IsLoopback(ip))))))
        throw new InvalidOperationException("Identity development accepts loopback URL bindings only; LAN deployment is not qualified.");
    if (builder.Configuration["operation"] == "initialize") PrivateState.Initialize(identity);
    builder.AddAccessIdentity(identity);
    builder.Services.AddScoped<VaultCrypto>();
    builder.Services.AddScoped<VaultService>();
    builder.Services.AddScoped<VaultTransfer>();
    builder.AddAccessProtocols(identity);
    if (identity.ProxyHosted) builder.Services.Configure<Microsoft.AspNetCore.Builder.ForwardedHeadersOptions>(options =>
    {
        options.ForwardedHeaders = Microsoft.AspNetCore.HttpOverrides.ForwardedHeaders.XForwardedProto |
            Microsoft.AspNetCore.HttpOverrides.ForwardedHeaders.XForwardedFor;
        options.ForwardLimit = 1;
        options.KnownIPNetworks.Clear();
        options.KnownProxies.Clear();
        foreach (var network in identity.TrustedProxyNetworks) options.KnownIPNetworks.Add(System.Net.IPNetwork.Parse(network));
    });
    builder.Services.AddRateLimiter(options => options.AddPolicy("signin", context =>
        RateLimitPartition.GetFixedWindowLimiter(context.Connection.RemoteIpAddress?.ToString() ?? "unknown",
            _ => new FixedWindowRateLimiterOptions { PermitLimit = 10, Window = TimeSpan.FromMinutes(1), QueueLimit = 0 })));
    builder.Services.AddRateLimiter(options => options.AddPolicy("vault", context =>
        RateLimitPartition.GetFixedWindowLimiter(context.User.FindFirst(System.Security.Claims.ClaimTypes.NameIdentifier)?.Value ?? context.Connection.RemoteIpAddress?.ToString() ?? "unknown",
            _ => new FixedWindowRateLimiterOptions { PermitLimit = 60, Window = TimeSpan.FromMinutes(1), QueueLimit = 0 })));
}
var app = builder.Build();
if (identity?.ProxyHosted == true) app.UseForwardedHeaders();
if (builder.Configuration["operation"] is { } operation)
{
    if (identity is null) throw new InvalidOperationException("Configure identity explicitly before controller operations.");
    try { await ControllerCommands.ExecuteAsync(app, operation); }
    catch (OperationCanceledException) { Console.Error.WriteLine("Controller operation cancelled; no account change committed."); Environment.ExitCode = 1; }
    catch (InvalidOperationException error) { Console.Error.WriteLine("Controller operation failed: "+error.Message); Environment.ExitCode = 1; }
    catch (DbUpdateException) { Console.Error.WriteLine("Controller database operation failed. Check protected state/schema and retry; no account change committed."); Environment.ExitCode = 1; }
    return;
}

app.UseExceptionHandler(error => error.Run(async context =>
{
    context.Response.StatusCode = 503;
    context.Response.Headers.CacheControl = "no-cache, no-store";
    context.Response.Headers.XContentTypeOptions = "nosniff";
    await context.Response.WriteAsJsonAsync(new { error = "Identity operation could not complete." });
}));
app.Use(async (context, next) =>
{
    if (context.Request.Path.StartsWithSegments("/vault") &&
        context.Features.Get<Microsoft.AspNetCore.Http.Features.IHttpMaxRequestBodySizeFeature>() is { IsReadOnly: false } size)
        size.MaxRequestBodySize = 4 * 1024 * 1024;
    context.Response.Headers.CacheControl = "no-cache, no-store";
    context.Response.Headers.Pragma = "no-cache";
    context.Response.Headers.XContentTypeOptions = "nosniff";
    // Browsers also apply form-action to redirects after a form submission. Permit
    // registered client origins so a password POST can finish the OIDC round trip.
    var formOrigins = identity is not null && context.Request.Path == "/account/login"
        ? " " + string.Join(" ", await context.RequestServices.GetRequiredService<ClientRegistration>().GetRedirectOriginsAsync()) : "";
    context.Response.Headers.ContentSecurityPolicy = "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; form-action 'self'"+formOrigins+"; frame-ancestors 'none'; base-uri 'none'";
    if (identity is not null && !context.Request.Path.StartsWithSegments("/health") &&
        (!context.Request.IsHttps || !string.Equals(context.Request.Host.Host, identity.Origin.Host, StringComparison.OrdinalIgnoreCase) ||
         (context.Request.Host.Port ?? 443) != identity.Origin.Port))
    {
        context.Response.StatusCode = 400;
        return;
    }
    await next(context);
});

if (identity is not null)
{
    app.UseAuthentication();
    app.UseAuthorization();
    app.UseRateLimiter();
    app.Use(async (http, next) =>
    {
        try
        {
            if (http.Request.Method == "POST" && app.Configuration.GetValue<bool>("HomeAccess:Maintenance") &&
                !http.Request.Path.StartsWithSegments("/connect") && http.Request.Path != "/account/login" &&
                http.Request.Path != "/account/logout" && http.Request.Path != "/account/passkey/options" && http.Request.Path != "/account/passkey/login")
            {
                http.Response.StatusCode = 503;
                await http.Response.WriteAsJsonAsync(new { error = "Account and vault changes are paused for maintenance. Try again shortly." });
                return;
            }
            if (http.Request.Method == "POST" && !http.Request.Path.StartsWithSegments("/connect"))
                await http.RequestServices.GetRequiredService<IAntiforgery>().ValidateRequestAsync(http);
            await next(http);
        }
        catch (AntiforgeryValidationException)
        {
            http.Response.StatusCode = 400;
            http.Response.ContentType = "text/html; charset=utf-8";
            await http.Response.WriteAsync("<!doctype html><html lang=\"en\"><title>Sign-in page expired</title><h1>Sign-in page expired</h1><p>Your session changed after this form was opened.</p><p><a href=\"/account/login\">Open a fresh sign-in page</a></p></html>");
        }
    });
    app.UseStaticFiles();
    app.MapAccountEndpoints();
    if (vaultEnabled) app.MapVault();
    if (!identity.Enrollment) app.MapAccessProtocols();
}

app.MapGet("/", (HttpContext http) => identity is not null ? Results.LocalRedirect(http.User.Identity?.IsAuthenticated == true ? "/account" : "/account/login") : Results.Json(new
{
    application = "Home Access",
    stage = identity is null ? "development-scaffold" : identity.Enrollment ? "restricted-enrollment" : "local-identity-development",
    identityAvailable = identity is not null,
    vaultAvailable = vaultEnabled,
    agentOperationsAvailable = false
}));
app.MapGet("/health/live", () => Results.Json(new { status = "alive" }));
app.MapGet("/health/ready", async (IServiceProvider services) =>
{
    if (identity?.ProxyHosted == true)
    {
        var db = services.GetRequiredService<AccessDbContext>();
        if (await db.Database.CanConnectAsync() && !db.Database.GetPendingMigrations().Any())
        {
            if (vaultEnabled) services.GetRequiredService<VaultCrypto>().VerifyCanary();
            return identity.SsoEnabled ? Results.Json(new { status = "identity-ready", identitySso = true, vaultAvailable = vaultEnabled, agentOperationsAvailable = false }) : Results.Json(new { status = "enrollment-ready", productionSso = false });
        }
    }
    return Results.Json(new { status = "not-ready", reason = "Identity is not production-qualified; vault and agent operations unavailable." }, statusCode: 503);
});

app.Run();

public partial class Program { }
