using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using HomeAccess.Identity;
using HomeAccess.Persistence;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.AspNetCore.WebUtilities;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Builder;

[assembly: CollectionBehavior(DisableTestParallelization = true)]

namespace HomeAccess.Tests;

public sealed class IdentityHost : WebApplicationFactory<Program>
{
    public IPAddress RemoteAddress { get; set; } = IPAddress.Loopback;
    protected override void ConfigureWebHost(IWebHostBuilder builder) => builder.ConfigureServices(services =>
        services.AddSingleton<IStartupFilter>(new TestConnection(this)));
    private sealed class TestConnection(IdentityHost host) : IStartupFilter
    {
        public Action<IApplicationBuilder> Configure(Action<IApplicationBuilder> next) => app =>
        {
            app.Use(async (http, continuation) => { http.Connection.RemoteIpAddress = host.RemoteAddress; await continuation(); });
            next(app);
        };
    }
    public const string Password = "Synthetic-only test passphrase 9471";
    public readonly string State = Path.Combine(Path.GetTempPath(), "home-access-tests-"+Guid.NewGuid());
    private readonly Dictionary<string, string?> previous = [];

    public IdentityHost(bool enrollment = false, bool sso = false, string? agentSubject = null, DateTimeOffset? agentExpiry = null, bool vault = false, bool maintenance = false)
    {
        foreach (var (key, value) in new Dictionary<string, string?> {
            ["HomeAccess__IdentityEnabled"] = "true", ["HomeAccess__PublicOrigin"] = "https://identity.example",
            ["HomeAccess__VaultEnabled"] = vault ? "true" : "false",
            ["HomeAccess__Maintenance"] = maintenance ? "true" : "false",
            ["HomeAccess__DataDirectory"] = State,
            ["HomeAccess__Stage"] = sso ? "Identity" : enrollment ? "Enrollment" : "LocalDevelopment",
            ["HomeAccess__TrustedProxyNetworks"] = enrollment || sso ? "10.42.0.0/16" : "",
            ["HomeAccess__AgentSubject"] = agentSubject,
            ["HomeAccess__AgentExpiresAt"] = agentExpiry?.ToString("O") })
        {
            previous[key] = Environment.GetEnvironmentVariable(key);
            Environment.SetEnvironmentVariable(key, value);
        }
        PrivateState.Initialize(new(State, new Uri("https://identity.example")));
    }

    public HttpClient Browser() => CreateClient(new() {
        BaseAddress = new Uri("https://identity.example"), AllowAutoRedirect = false, HandleCookies = true });

    public async Task InitializeAsync()
    {
        using var scope = Services.CreateScope();
        await scope.ServiceProvider.GetRequiredService<AccessDbContext>().Database.MigrateAsync();
        if (scope.ServiceProvider.GetRequiredService<Microsoft.Extensions.Configuration.IConfiguration>().GetValue<bool>("HomeAccess:VaultEnabled"))
            scope.ServiceProvider.GetRequiredService<HomeAccess.Vault.VaultCrypto>().Initialize(false);
    }

    public async Task<string> EnrollAsync(bool admin, string name = "member")
    {
        using var scope = Services.CreateScope();
        var id = Guid.NewGuid().ToString();
        await scope.ServiceProvider.GetRequiredService<AccountProvisioner>().CreateAsync(id, name, Password, admin);
        return id;
    }

    public static async Task<HttpResponseMessage> LoginAsync(HttpClient client, string name, string password = Password)
    {
        var page = await client.GetStringAsync("/account/login");
        var token = Regex.Match(page, "name=\"csrf-token\" content=\"([^\"]+)\"").Groups[1].Value;
        var request = new HttpRequestMessage(HttpMethod.Post, "/account/login") {
            Content = new FormUrlEncodedContent(new Dictionary<string, string> { ["username"] = name, ["password"] = password }) };
        request.Headers.Add("X-CSRF-TOKEN", WebUtility.HtmlDecode(token));
        return await client.SendAsync(request);
    }

    protected override void Dispose(bool disposing)
    {
        base.Dispose(disposing);
        foreach (var (key, value) in previous) Environment.SetEnvironmentVariable(key, value);
        // Only this fixture's explicitly named temporary directory may be deleted.
        if (Directory.Exists(State) && Path.GetDirectoryName(State) == Path.GetTempPath().TrimEnd(Path.DirectorySeparatorChar) &&
            Path.GetFileName(State).StartsWith("home-access-tests-", StringComparison.Ordinal))
        {
            Microsoft.Data.Sqlite.SqliteConnection.ClearAllPools();
            Directory.Delete(State, true);
        }
    }
}

public sealed class IdentityTests
{
    [Fact]
    public async Task BrowserEnrollmentAndPasswordChangeWorkFromFreshBootstrap()
    {
        using var host = new IdentityHost();
        await host.InitializeAsync();
        var administrator = await host.EnrollAsync(true, "operator");
        using var browser = host.Browser();
        await IdentityHost.LoginAsync(browser, "operator");
        async Task<HttpResponseMessage> Post(HttpClient client, string page, string target, Dictionary<string,string> values)
        {
            var html = await client.GetStringAsync(page);
            values["__RequestVerificationToken"] = WebUtility.HtmlDecode(Regex.Match(html, "name=\"csrf-token\" content=\"([^\"]+)\"").Groups[1].Value);
            return await client.PostAsync(target, new FormUrlEncodedContent(values));
        }
        var enrollment = new Dictionary<string,string> { ["username"]="new-member", ["password"]=IdentityHost.Password,
            ["confirmation"]=IdentityHost.Password, ["role"]=AccessRoles.Administrator };
        Assert.Equal(HttpStatusCode.BadRequest, (await browser.PostAsync("/admin/accounts", new FormUrlEncodedContent(enrollment))).StatusCode);
        Assert.Equal(HttpStatusCode.Redirect, (await Post(browser,"/admin","/admin/accounts",enrollment)).StatusCode);
        using (var scope = host.Services.CreateScope())
        {
            var users = scope.ServiceProvider.GetRequiredService<Microsoft.AspNetCore.Identity.UserManager<AccessUser>>();
            var member = (await users.FindByNameAsync("new-member"))!;
            Assert.False(await users.IsInRoleAsync(member,AccessRoles.Administrator));
            Assert.True(await users.IsInRoleAsync(member,AccessRoles.Household));
            var audit = await scope.ServiceProvider.GetRequiredService<AccessDbContext>().AuditEntries.SingleAsync(x=>x.SubjectId==member.Id);
            Assert.Equal(administrator,audit.ActorId);
        }
        using var memberBrowser = host.Browser();
        using var oldSession = host.Browser();
        await IdentityHost.LoginAsync(memberBrowser,"new-member");
        await IdentityHost.LoginAsync(oldSession,"new-member");
        Assert.Equal(HttpStatusCode.Forbidden,(await Post(memberBrowser,"/account","/admin/accounts",enrollment)).StatusCode);
        const string replacement = "Another synthetic passphrase 6952";
        Assert.Equal(HttpStatusCode.Redirect,(await Post(memberBrowser,"/account","/account/password",new() {
            ["currentPassword"]=IdentityHost.Password,["newPassword"]=replacement,["confirmation"]=replacement })).StatusCode);
        Assert.NotEqual(HttpStatusCode.OK,(await oldSession.GetAsync("/account")).StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized,(await IdentityHost.LoginAsync(memberBrowser,"new-member")).StatusCode);
        Assert.Equal(HttpStatusCode.Redirect,(await IdentityHost.LoginAsync(memberBrowser,"new-member",replacement)).StatusCode);
    }

    [Fact]
    public async Task AccountMenuAndLogoutConfirmationPreserveCsrfAndSessionBoundaries()
    {
        using var host = new IdentityHost();
        await host.InitializeAsync();
        var id = await host.EnrollAsync(true,"operator");
        using var browser = host.Browser();
        var signedOut = await browser.GetAsync("/account/logout");
        Assert.Equal(HttpStatusCode.OK,signedOut.StatusCode);
        Assert.Contains("No Home Access session is active",await signedOut.Content.ReadAsStringAsync());
        await IdentityHost.LoginAsync(browser,"operator");
        var account = await browser.GetStringAsync("/account");
        Assert.Contains("aria-label=\"Account menu\"",account);
        Assert.Contains(id,account);
        Assert.Contains("Home Access · Profile",account);
        var confirmation = await browser.GetStringAsync("/account/logout");
        Assert.Equal(HttpStatusCode.OK,(await browser.GetAsync("/account")).StatusCode);
        Assert.Equal(HttpStatusCode.BadRequest,(await browser.PostAsync("/account/logout",new FormUrlEncodedContent(new Dictionary<string,string>()))).StatusCode);
        var token = WebUtility.HtmlDecode(Regex.Match(confirmation,"name=\"csrf-token\" content=\"([^\"]+)\"").Groups[1].Value);
        var request = new HttpRequestMessage(HttpMethod.Post,"/account/logout");
        request.Headers.Add("X-CSRF-TOKEN",token);
        Assert.Equal(HttpStatusCode.Redirect,(await browser.SendAsync(request)).StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized,(await browser.GetAsync("/account")).StatusCode);
        Assert.Contains("No Home Access session is active",await browser.GetStringAsync("/account/logout"));
    }

    [Fact]
    public async Task BrowserPasswordFormWorksAndARepeatedStaleFormExplainsHowToRecover()
    {
        using var host = new IdentityHost();
        await host.InitializeAsync();
        await host.EnrollAsync(true,"operator");
        using var browser=host.Browser();
        var page=await browser.GetStringAsync("/account/login");
        var token=WebUtility.HtmlDecode(Regex.Match(page,"name=\"csrf-token\" content=\"([^\"]+)\"").Groups[1].Value);
        var fields=new Dictionary<string,string> { ["username"]="operator",["password"]=IdentityHost.Password,["__RequestVerificationToken"]=token };
        Assert.Equal(HttpStatusCode.Redirect,(await browser.PostAsync("/account/login",new FormUrlEncodedContent(fields))).StatusCode);
        var repeated=await browser.PostAsync("/account/login",new FormUrlEncodedContent(fields));
        Assert.Equal(HttpStatusCode.BadRequest,repeated.StatusCode);
        Assert.Contains("Sign-in page expired",await repeated.Content.ReadAsStringAsync());
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task AgentExpiryAndFinalHumanAdministratorAreEnforced(bool expired)
    {
        var id = Guid.NewGuid().ToString();
        using var host = new IdentityHost(agentSubject:id,agentExpiry:DateTimeOffset.UtcNow.AddDays(expired ? -1 : 1));
        await host.InitializeAsync();
        var master = await host.EnrollAsync(true,"operator");
        using (var scope = host.Services.CreateScope())
        {
            var accounts = scope.ServiceProvider.GetRequiredService<AccountProvisioner>();
            var agent = await accounts.CreateAdditionalAdministratorAsync(id,"master-agent",IdentityHost.Password);
            var noAgentPolicy = new IdentitySettings(host.State,new Uri("https://identity.example"));
            Assert.False(await noAgentPolicy.IsActiveAsync(agent,scope.ServiceProvider.GetRequiredService<Microsoft.AspNetCore.Identity.UserManager<AccessUser>>()));
            Assert.Equal(!expired,scope.ServiceProvider.GetRequiredService<IdentitySettings>().IsActive(agent));
            if (expired) await Assert.ThrowsAsync<UnauthorizedAccessException>(()=>accounts.SetEnabledAsync(id,master,false));
            else await Assert.ThrowsAsync<InvalidOperationException>(()=>accounts.SetEnabledAsync(id,master,false));
            await Assert.ThrowsAsync<InvalidOperationException>(()=>accounts.SetEnabledAsync(master,master,false));
        }
        using var browser=host.Browser();
        Assert.Equal(expired ? HttpStatusCode.Unauthorized : HttpStatusCode.Redirect,(await IdentityHost.LoginAsync(browser,"master-agent")).StatusCode);
    }

    [Fact]
    public void AgentLifetimesNeverExtendBeyondAbsoluteDeadline()
    {
        var id=Guid.NewGuid().ToString();
        var settings=new IdentitySettings(Path.GetTempPath(),new Uri("https://identity.example")) {
            AgentSubject=id,AgentExpiresAt=DateTimeOffset.UtcNow.AddSeconds(40) };
        Assert.InRange(settings.BoundLifetime(new AccessUser {Id=id},TimeSpan.FromHours(4)).TotalSeconds,1,40);
        Assert.Equal(TimeSpan.FromHours(4),settings.BoundLifetime(new AccessUser {Id="human"},TimeSpan.FromHours(4)));
        settings=settings with {AgentExpiresAt=DateTimeOffset.UtcNow.AddSeconds(-1)};
        Assert.False(settings.IsActive(new AccessUser {Id=id}));
        Assert.Equal(TimeSpan.Zero,settings.BoundLifetime(new AccessUser {Id=id},TimeSpan.FromHours(4)));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task HostedIdentityConfidentialPkceRefreshRequiresClientSecretAndHonorsRevocation(bool agentLogin)
    {
        var agentId=Guid.NewGuid().ToString();
        var deadline=DateTimeOffset.UtcNow.AddSeconds(45);
        using var host = new IdentityHost(sso: true,agentSubject:agentLogin ? agentId : null,agentExpiry:agentLogin ? deadline : null);
        await host.InitializeAsync();
        var administrator = await host.EnrollAsync(true, "operator");
        if (agentLogin)
        {
            using var scope=host.Services.CreateScope();
            await scope.ServiceProvider.GetRequiredService<AccountProvisioner>().CreateAdditionalAdministratorAsync(agentId,"machine",IdentityHost.Password);
        }
        const string secret = "Synthetic-only confidential client secret 123456789";
        using (var scope = host.Services.CreateScope())
            await scope.ServiceProvider.GetRequiredService<ClientRegistration>().RegisterConfidentialAsync("nexus", "https://home.example/oauth2/callback", secret);
        using var browser = host.Browser();
        var signInPage = await browser.GetAsync("/account/login");
        var policy = string.Join(" ", signInPage.Headers.GetValues("Content-Security-Policy"));
        Assert.Contains("form-action 'self' https://home.example;", policy);
        Assert.DoesNotContain("https://unregistered.example", policy);
        Assert.Contains("identity-ready", await browser.GetStringAsync("/health/ready"));
        await IdentityHost.LoginAsync(browser, agentLogin ? "machine" : "operator");
        var verifier = new string('a',64);
        var challenge = WebEncoders.Base64UrlEncode(SHA256.HashData(Encoding.ASCII.GetBytes(verifier)));
        var response = await browser.GetAsync(QueryHelpers.AddQueryString("/connect/authorize", new Dictionary<string,string?> {
            ["client_id"]="nexus", ["redirect_uri"]="https://home.example/oauth2/callback", ["response_type"]="code",
            ["scope"]="openid profile offline_access", ["nonce"]="test-nonce", ["code_challenge"]=challenge, ["code_challenge_method"]="S256" }));
        var code = QueryHelpers.ParseQuery(response.Headers.Location!.Query)["code"].ToString();
        Assert.NotEmpty(code);
        var fields = new Dictionary<string,string> { ["grant_type"]="authorization_code",["client_id"]="nexus",
            ["redirect_uri"]="https://home.example/oauth2/callback",["code"] = code, ["code_verifier"]=verifier };
        Assert.NotEqual(HttpStatusCode.OK, (await browser.PostAsync("/connect/token",new FormUrlEncodedContent(fields))).StatusCode);
        fields["client_secret"] = secret;
        var exchange = await browser.PostAsync("/connect/token",new FormUrlEncodedContent(fields));
        Assert.Equal(HttpStatusCode.OK, exchange.StatusCode);
        using var tokens = JsonDocument.Parse(await exchange.Content.ReadAsStringAsync());
        var shortIdToken=new Microsoft.IdentityModel.JsonWebTokens.JsonWebTokenHandler().ReadJsonWebToken(tokens.RootElement.GetProperty("id_token").GetString());
        Assert.True(shortIdToken.ValidTo <= DateTime.UtcNow.AddSeconds(125));
        if (agentLogin)
        {
            Assert.InRange(tokens.RootElement.GetProperty("expires_in").GetInt32(),1,45);
            var idToken=new Microsoft.IdentityModel.JsonWebTokens.JsonWebTokenHandler().ReadJsonWebToken(tokens.RootElement.GetProperty("id_token").GetString());
            Assert.True(idToken.ValidTo <= deadline.UtcDateTime);
            using var scope=host.Services.CreateScope();
            var manager=scope.ServiceProvider.GetRequiredService<OpenIddict.Abstractions.IOpenIddictTokenManager>();
            await foreach (var issued in manager.FindBySubjectAsync(agentId))
                Assert.True(await manager.GetExpirationDateAsync(issued) <= deadline);
        }
        var refresh = new Dictionary<string,string> { ["grant_type"]="refresh_token", ["client_id"]="nexus",
            ["client_secret"]=secret,["refresh_token"]=tokens.RootElement.GetProperty("refresh_token").GetString()! };
        var renewed = await browser.PostAsync("/connect/token",new FormUrlEncodedContent(refresh));
        Assert.Equal(HttpStatusCode.OK, renewed.StatusCode);
        using var replacement = JsonDocument.Parse(await renewed.Content.ReadAsStringAsync());
        refresh["refresh_token"] = replacement.RootElement.GetProperty("refresh_token").GetString()!;
        using (var scope = host.Services.CreateScope())
        {
            var accounts = scope.ServiceProvider.GetRequiredService<AccountProvisioner>();
            var backup = Guid.NewGuid().ToString();
            await accounts.CreateAdditionalAdministratorAsync(backup,"backup",IdentityHost.Password);
            await accounts.SetEnabledAsync(backup,agentLogin ? agentId : administrator,false);
        }
        Assert.NotEqual(HttpStatusCode.OK, (await browser.PostAsync("/connect/token",new FormUrlEncodedContent(refresh))).StatusCode);
    }

    [Fact]
    public async Task EnrollmentExposesSetupReadinessButCannotIssueProtocolTokens()
    {
        using var host = new IdentityHost(enrollment: true);
        await host.InitializeAsync();
        using var browser = host.Browser();
        var readiness = await browser.GetStringAsync("/health/ready");
        Assert.Contains("enrollment-ready", readiness);
        Assert.Contains("\"productionSso\":false", readiness);
        Assert.NotEqual(HttpStatusCode.OK, (await browser.PostAsync("/connect/token",
            new FormUrlEncodedContent(new Dictionary<string, string> { ["grant_type"] = "client_credentials" }))).StatusCode);
        Assert.NotEqual(HttpStatusCode.OK, (await browser.GetAsync("/connect/authorize?client_id=unregistered&response_type=code")).StatusCode);
        using var spoof = new HttpRequestMessage(HttpMethod.Get, "http://identity.example/account/login");
        spoof.Headers.Add("X-Forwarded-Proto", "https");
        Assert.Equal(HttpStatusCode.BadRequest, (await browser.SendAsync(spoof)).StatusCode);
        host.RemoteAddress = IPAddress.Parse("10.42.0.10");
        using var trusted = new HttpRequestMessage(HttpMethod.Get, "http://identity.example/account/login");
        trusted.Headers.Add("X-Forwarded-Proto", "https");
        Assert.Equal(HttpStatusCode.OK, (await browser.SendAsync(trusted)).StatusCode);
    }

    [Theory]
    [InlineData("")]
    [InlineData("0.0.0.0/0")]
    [InlineData("::/0")]
    [InlineData("invalid")]
    public void EnrollmentRejectsMissingOrUnboundedProxyTrust(string networks)
    {
        var config = new Microsoft.Extensions.Configuration.ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["HomeAccess:IdentityEnabled"] = "true",
                ["HomeAccess:DataDirectory"] = Path.GetTempPath(), ["HomeAccess:PublicOrigin"] = "https://identity.example",
                ["HomeAccess:Stage"] = "Enrollment", ["HomeAccess:TrustedProxyNetworks"] = networks }).Build();
        Assert.Throws<InvalidOperationException>(() => IdentitySettings.Read(config));
    }

    [Fact]
    public async Task ExplicitMigrationsCreateIdentityPasskeyProtocolAndAuditStores()
    {
        using var host = new IdentityHost();
        await host.InitializeAsync();
        using var scope = host.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<AccessDbContext>();
        Assert.False(db.Database.HasPendingModelChanges());
        var tables = await db.Database.SqlQueryRaw<string>("SELECT name AS Value FROM sqlite_master WHERE type='table'").ToListAsync();
        Assert.Contains("AspNetUserPasskeys", tables);
        Assert.Contains("OpenIddictTokens", tables);
        Assert.Contains("AuditEntries", tables);
    }

    [Fact]
    public async Task BootstrapIsExplicitOneTimeAndPasswordIsNotStoredAsPlaintext()
    {
        using var host = new IdentityHost();
        await host.InitializeAsync();
        var id = await host.EnrollAsync(true, "operator");
        await Assert.ThrowsAsync<InvalidOperationException>(() => host.EnrollAsync(true, "another"));
        using var scope = host.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<AccessDbContext>();
        Assert.Single(await db.Users.ToListAsync());
        var user = await db.Users.SingleAsync();
        Assert.Equal(id, user.Id);
        Assert.NotEqual(IdentityHost.Password, user.PasswordHash);
        Assert.Single(await db.AuditEntries.ToListAsync());
        Assert.DoesNotContain(IdentityHost.Password, JsonSerializer.Serialize(await db.AuditEntries.ToListAsync()));
    }

    [Fact]
    public async Task AuditFailureRollsBackAccountAndRoleAssignment()
    {
        using var host = new IdentityHost();
        await host.InitializeAsync();
        using (var scope = host.Services.CreateScope())
            await scope.ServiceProvider.GetRequiredService<AccessDbContext>().Database.ExecuteSqlRawAsync(
                "CREATE TRIGGER reject_audit BEFORE INSERT ON AuditEntries BEGIN SELECT RAISE(FAIL, 'audit unavailable'); END;");
        await Assert.ThrowsAsync<DbUpdateException>(() => host.EnrollAsync(true, "operator"));
        using var check = host.Services.CreateScope();
        Assert.Empty(await check.ServiceProvider.GetRequiredService<AccessDbContext>().Users.ToListAsync());
    }

    [Fact]
    public async Task NoPublicSignupAndCrossSiteLoginIsRejected()
    {
        using var host = new IdentityHost();
        await host.InitializeAsync();
        using var client = host.Browser();
        Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync("/account/register")).StatusCode);
        Assert.Equal(HttpStatusCode.BadRequest, (await client.PostAsync("/account/login", new FormUrlEncodedContent(
            new Dictionary<string, string> { ["username"] = "operator", ["password"] = IdentityHost.Password }))).StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, (await client.GetAsync("/account")).StatusCode);
    }

    [Fact]
    public async Task HouseholdCannotReadAdministrationAndDisableRevokesExistingSession()
    {
        using var host = new IdentityHost();
        await host.InitializeAsync();
        var admin = await host.EnrollAsync(true, "operator");
        var member = await host.EnrollAsync(false);
        using var client = host.Browser();
        Assert.Equal(HttpStatusCode.Redirect, (await IdentityHost.LoginAsync(client, "member")).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await client.GetAsync("/account")).StatusCode);
        Assert.Equal(HttpStatusCode.Forbidden, (await client.GetAsync("/admin")).StatusCode);
        using (var scope = host.Services.CreateScope())
            await scope.ServiceProvider.GetRequiredService<AccountProvisioner>().SetEnabledAsync(admin, member, false);
        Assert.Equal(HttpStatusCode.Unauthorized, (await client.GetAsync("/account")).StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, (await IdentityHost.LoginAsync(client, "member")).StatusCode);
    }

    [Fact]
    public async Task CannotDisableLastAdministratorOrUseHouseholdAsAdministrator()
    {
        using var host = new IdentityHost();
        await host.InitializeAsync();
        var admin = await host.EnrollAsync(true, "operator");
        var member = await host.EnrollAsync(false);
        using var scope = host.Services.CreateScope();
        var accounts = scope.ServiceProvider.GetRequiredService<AccountProvisioner>();
        await Assert.ThrowsAsync<InvalidOperationException>(() => accounts.SetEnabledAsync(admin, admin, false));
        await Assert.ThrowsAsync<UnauthorizedAccessException>(() => accounts.SetEnabledAsync(member, admin, false));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task PasswordPkceCodeFlowWorksForMembersAndAdministratorsAndRejectsProtocolAbuse(bool administratorLogin)
    {
        using var host = new IdentityHost();
        await host.InitializeAsync();
        var administrator = await host.EnrollAsync(true, "operator");
        var member = await host.EnrollAsync(false);
        using (var scope = host.Services.CreateScope())
            await scope.ServiceProvider.GetRequiredService<ClientRegistration>().RegisterAsync("sample", "https://app.example/callback");
        using var client = host.Browser();
        Assert.Equal(HttpStatusCode.Redirect, (await IdentityHost.LoginAsync(client, administratorLogin ? "operator" : "member")).StatusCode);
        var verifier = new string('a', 64);
        var challenge = Microsoft.AspNetCore.WebUtilities.WebEncoders.Base64UrlEncode(SHA256.HashData(Encoding.ASCII.GetBytes(verifier)));
        var fields = new Dictionary<string, string?> { ["client_id"] = "sample", ["redirect_uri"] = "https://app.example/callback",
            ["response_type"] = "code", ["scope"] = "openid profile", ["state"] = "synthetic-state", ["nonce"] = "synthetic-nonce",
            ["code_challenge"] = challenge, ["code_challenge_method"] = "S256" };
        var authorize = await client.GetAsync(QueryHelpers.AddQueryString("/connect/authorize", fields));
        Assert.Equal(HttpStatusCode.Redirect, authorize.StatusCode);
        var query = QueryHelpers.ParseQuery(authorize.Headers.Location!.Query);
        Assert.Equal("synthetic-state", query["state"]);
        var code = query["code"].ToString();
        Assert.NotEmpty(code);
        var tokenFields = new Dictionary<string, string> { ["grant_type"] = "authorization_code", ["client_id"] = "sample",
            ["redirect_uri"] = "https://app.example/callback", ["code_verifier"] = verifier, ["code"] = code };
        var tokenResponse = await client.PostAsync("/connect/token", new FormUrlEncodedContent(tokenFields));
        Assert.Equal(HttpStatusCode.OK, tokenResponse.StatusCode);
        using var token = JsonDocument.Parse(await tokenResponse.Content.ReadAsStringAsync());
        Assert.True(token.RootElement.TryGetProperty("id_token", out _));
        using var discovery = JsonDocument.Parse(await client.GetStringAsync("/.well-known/openid-configuration"));
        var jwks = new Microsoft.IdentityModel.Tokens.JsonWebKeySet(await client.GetStringAsync(
            discovery.RootElement.GetProperty("jwks_uri").GetString()));
        var validation = await new Microsoft.IdentityModel.JsonWebTokens.JsonWebTokenHandler().ValidateTokenAsync(
            token.RootElement.GetProperty("id_token").GetString(), new Microsoft.IdentityModel.Tokens.TokenValidationParameters {
                ValidateIssuer = true, ValidIssuer = "https://identity.example/", ValidateAudience = true, ValidAudience = "sample",
                IssuerSigningKeys = jwks.GetSigningKeys(), ValidateLifetime = true, ClockSkew = TimeSpan.Zero });
        Assert.True(validation.IsValid, validation.Exception?.Message);
        Assert.Equal("synthetic-nonce", validation.Claims["nonce"]);
        Assert.False(validation.Claims.ContainsKey("ha:stamp"));
        var api = new HttpRequestMessage(HttpMethod.Get, "/connect/userinfo");
        api.Headers.Authorization = new("Bearer", token.RootElement.GetProperty("access_token").GetString());
        var info = await client.SendAsync(api);
        Assert.Equal(HttpStatusCode.OK, info.StatusCode);
        using var profile = JsonDocument.Parse(await info.Content.ReadAsStringAsync());
        var subject = administratorLogin ? administrator : member;
        Assert.Equal(subject, profile.RootElement.GetProperty("sub").GetString());
        Assert.False(string.IsNullOrEmpty(profile.RootElement.GetProperty("preferred_username").GetString()));
        using (var scope = host.Services.CreateScope())
        {
            var accounts = scope.ServiceProvider.GetRequiredService<AccountProvisioner>();
            var actor = administrator;
            if (administratorLogin)
            {
                actor = Guid.NewGuid().ToString();
                await accounts.CreateAdditionalAdministratorAsync(actor, "backup-operator", IdentityHost.Password);
            }
            await accounts.SetEnabledAsync(actor, subject, false);
            await accounts.SetEnabledAsync(actor, subject, true);
        }
        var revoked = new HttpRequestMessage(HttpMethod.Get, "/connect/userinfo");
        revoked.Headers.Authorization = new("Bearer", token.RootElement.GetProperty("access_token").GetString());
        Assert.Equal(HttpStatusCode.Unauthorized, (await client.SendAsync(revoked)).StatusCode);
        Assert.Equal(HttpStatusCode.BadRequest, (await client.PostAsync("/connect/token", new FormUrlEncodedContent(tokenFields))).StatusCode);
        fields["redirect_uri"] = "https://other.example/callback";
        Assert.Equal(HttpStatusCode.BadRequest, (await client.GetAsync(QueryHelpers.AddQueryString("/connect/authorize", fields))).StatusCode);
        fields["redirect_uri"] = "https://app.example/callback";
        fields["scope"] = "openid roles";
        var denied = await client.GetAsync(QueryHelpers.AddQueryString("/connect/authorize", fields));
        Assert.True(denied.StatusCode == HttpStatusCode.BadRequest || denied.Headers.Location?.Query.Contains("error=") == true);
    }

    [Fact]
    public async Task SilentAuthorizationDoesNotInteractAndPkceIsMandatory()
    {
        using var host = new IdentityHost();
        await host.InitializeAsync();
        using (var scope = host.Services.CreateScope())
            await scope.ServiceProvider.GetRequiredService<ClientRegistration>().RegisterAsync("sample", "https://app.example/callback");
        using var client = host.Browser();
        var query = new Dictionary<string, string?> { ["client_id"] = "sample", ["redirect_uri"] = "https://app.example/callback",
            ["response_type"] = "code", ["scope"] = "openid", ["prompt"] = "none",
            ["code_challenge"] = new string('a', 43), ["code_challenge_method"] = "S256" };
        var response = await client.GetAsync(QueryHelpers.AddQueryString("/connect/authorize", query));
        Assert.Equal("app.example", response.Headers.Location!.Host);
        Assert.Equal("login_required", QueryHelpers.ParseQuery(response.Headers.Location.Query)["error"]);
        query.Remove("code_challenge");
        var rejected = await client.GetAsync(QueryHelpers.AddQueryString("/connect/authorize", query));
        Assert.True(rejected.StatusCode == HttpStatusCode.BadRequest || rejected.Headers.Location?.Query.Contains("error=") == true);
    }

    [Fact]
    public async Task FreshPasswordAdministratorCanChangeAccountsAndPasskeyEnrollmentRemainsOptional()
    {
        using var host = new IdentityHost();
        await host.InitializeAsync();
        await host.EnrollAsync(true, "operator");
        var member = await host.EnrollAsync(false);
        using var client = host.Browser();
        await IdentityHost.LoginAsync(client, "operator");
        var page = await client.GetStringAsync("/account");
        var token = Regex.Match(page, "name=\"csrf-token\" content=\"([^\"]+)\"").Groups[1].Value;
        var creation = new HttpRequestMessage(HttpMethod.Post, "/account/passkey/enroll/options");
        creation.Headers.Add("X-CSRF-TOKEN", WebUtility.HtmlDecode(token));
        using var options = JsonDocument.Parse(await (await client.SendAsync(creation)).Content.ReadAsStringAsync());
        Assert.Equal("identity.example", options.RootElement.GetProperty("rp").GetProperty("id").GetString());
        Assert.Equal("required", options.RootElement.GetProperty("authenticatorSelection").GetProperty("userVerification").GetString());
        var request = new HttpRequestMessage(HttpMethod.Post, "/admin/account-state") {
            Content = new FormUrlEncodedContent(new Dictionary<string, string> { ["subject"] = member, ["enabled"] = "false" }) };
        request.Headers.Add("X-CSRF-TOKEN", WebUtility.HtmlDecode(token));
        Assert.Equal(HttpStatusCode.Redirect, (await client.SendAsync(request)).StatusCode);
        using var scope = host.Services.CreateScope();
        Assert.False((await scope.ServiceProvider.GetRequiredService<AccessDbContext>().Users.FindAsync(member))!.Enabled);
    }

    [Theory]
    [InlineData("password")]
    [InlineData("passkey")]
    public void FreshSignInPolicyAcceptsEitherMethodAndRejectsExpiredOrFutureAuthentication(string method)
    {
        var now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        System.Security.Claims.ClaimsPrincipal Principal(long time) => new(new System.Security.Claims.ClaimsIdentity([
            new("ha:method", method), new("auth_time", time.ToString())], "test"));
        Assert.True(IdentitySessions.IsFresh(Principal(now)));
        Assert.False(IdentitySessions.IsFresh(Principal(now-301)));
        Assert.False(IdentitySessions.IsFresh(Principal(now+60)));
    }

    [Fact]
    public async Task FailedPasswordsLockOutAndInvalidPasskeyCannotCreateSession()
    {
        using var host = new IdentityHost();
        await host.InitializeAsync();
        await host.EnrollAsync(false);
        using var client = host.Browser();
        for (var i = 0; i < 5; i++)
            Assert.Equal(HttpStatusCode.Unauthorized, (await IdentityHost.LoginAsync(client, "member", "incorrect")).StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, (await IdentityHost.LoginAsync(client, "member")).StatusCode);
        var page = await client.GetStringAsync("/account/login");
        var token = Regex.Match(page, "name=\"csrf-token\" content=\"([^\"]+)\"").Groups[1].Value;
        var invalid = new HttpRequestMessage(HttpMethod.Post, "/account/passkey/login") { Content = new StringContent("{}", Encoding.UTF8, "application/json") };
        invalid.Headers.Add("X-CSRF-TOKEN", WebUtility.HtmlDecode(token));
        Assert.Equal(HttpStatusCode.Unauthorized, (await client.SendAsync(invalid)).StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, (await client.GetAsync("/account")).StatusCode);
    }

    [Fact]
    public async Task ControllerRecoveryRequiresExactOperatorAndRevokesTheOldSession()
    {
        using var host = new IdentityHost();
        await host.InitializeAsync();
        var admin = await host.EnrollAsync(true, "operator");
        using var client = host.Browser();
        await IdentityHost.LoginAsync(client, "operator");
        using (var scope = host.Services.CreateScope())
        {
            var accounts = scope.ServiceProvider.GetRequiredService<AccountProvisioner>();
            await Assert.ThrowsAsync<InvalidOperationException>(() => accounts.RecoverOperatorAsync(admin, "another", IdentityHost.Password));
            await accounts.RecoverOperatorAsync(admin, "operator", "Different synthetic recovery passphrase 9471");
        }
        Assert.Equal(HttpStatusCode.Unauthorized, (await client.GetAsync("/account")).StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, (await IdentityHost.LoginAsync(client, "operator")).StatusCode);
        Assert.Equal(HttpStatusCode.Redirect, (await IdentityHost.LoginAsync(client, "operator", "Different synthetic recovery passphrase 9471")).StatusCode);
    }

    [Fact]
    public async Task AdditionalAdministratorIsExplicitAndCanDisableAnAccountWithoutRemovingLastAdministrator()
    {
        using var host = new IdentityHost();
        await host.InitializeAsync();
        var first = await host.EnrollAsync(true, "operator");
        using var scope = host.Services.CreateScope();
        var accounts = scope.ServiceProvider.GetRequiredService<AccountProvisioner>();
        var second = await accounts.CreateAdditionalAdministratorAsync(Guid.NewGuid().ToString(), "second", IdentityHost.Password);
        await accounts.SetEnabledAsync(first, second.Id, false);
        Assert.False((await scope.ServiceProvider.GetRequiredService<AccessDbContext>().Users.SingleAsync(x => x.Id == second.Id)).Enabled);
        await Assert.ThrowsAsync<InvalidOperationException>(() => accounts.SetEnabledAsync(first, first, false));
    }

    [Fact]
    public void InitializationCannotOverwriteAnOrdinaryDirectoryOrRegenerateLostKeysForAnExistingDatabase()
    {
        var path = Path.Combine(Path.GetTempPath(), "home-access-tests-"+Guid.NewGuid());
        Directory.CreateDirectory(path);
        try
        {
            File.WriteAllText(Path.Combine(path, "operator-file.txt"), "synthetic preserved content");
            Assert.Throws<InvalidOperationException>(() => PrivateState.Initialize(new(path, new Uri("https://identity.example"))));
            Assert.Equal("synthetic preserved content", File.ReadAllText(Path.Combine(path, "operator-file.txt")));
            File.Delete(Path.Combine(path, "operator-file.txt"));
            PrivateState.Initialize(new(path, new Uri("https://identity.example")));
            File.WriteAllText(Path.Combine(path, "identity.sqlite3"), "synthetic existing state marker");
            File.Delete(Path.Combine(path, "keys", "encryption.pfx"));
            Assert.Throws<InvalidOperationException>(() => PrivateState.Initialize(new(path, new Uri("https://identity.example"))));
            Assert.False(File.Exists(Path.Combine(path, "keys", "encryption.pfx")));
        }
        finally
        {
            if (Path.GetDirectoryName(path) == Path.GetTempPath().TrimEnd(Path.DirectorySeparatorChar) &&
                Path.GetFileName(path).StartsWith("home-access-tests-", StringComparison.Ordinal)) Directory.Delete(path, true);
        }
    }

    [Fact]
    public async Task ValidPasswordCannotIssueCookieWhenAuditPersistenceFails()
    {
        using var host = new IdentityHost();
        await host.InitializeAsync();
        await host.EnrollAsync(false);
        using (var scope = host.Services.CreateScope())
            await scope.ServiceProvider.GetRequiredService<AccessDbContext>().Database.ExecuteSqlRawAsync(
                "CREATE TRIGGER reject_audit BEFORE INSERT ON AuditEntries BEGIN SELECT RAISE(FAIL, 'audit unavailable'); END;");
        using var client = host.Browser();
        var response = await IdentityHost.LoginAsync(client, "member");
        Assert.Equal(HttpStatusCode.ServiceUnavailable, response.StatusCode);
        Assert.DoesNotContain(IdentityHost.Password, await response.Content.ReadAsStringAsync());
        Assert.False(response.Headers.TryGetValues("Set-Cookie", out var cookies) && cookies.Any(x => x.StartsWith("__Host-HomeAccess=", StringComparison.Ordinal)));
        Assert.Equal(HttpStatusCode.Unauthorized, (await client.GetAsync("/account")).StatusCode);
    }
}
