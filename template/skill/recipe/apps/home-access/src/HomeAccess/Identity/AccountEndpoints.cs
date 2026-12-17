using System.Net;
using HomeAccess.Persistence;
using Microsoft.AspNetCore.Antiforgery;
using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;

namespace HomeAccess.Identity;

public static class AccountEndpoints
{
    private const string LeaseFields = """
        <fieldset class="lease-fields"><legend>Access lease</legend>
        <label>Timing<select name="leaseMode"><option value="days">Number of days from now</option><option value="date">Exact end date and time</option><option value="none">No end date (human only)</option></select></label>
        <label>Days<input name="leaseDays" type="number" min="1" max="3650" value="30"></label>
        <label>End date and time (your local timezone)<input name="leaseLocal" type="datetime-local"></label>
        <input name="leaseUtc" type="hidden"><p class="timezone-hint"></p></fieldset>
        """;

    private static DateTimeOffset? ReadLease(IFormCollection form)
    {
        var mode = form["leaseMode"].ToString();
        if (mode is "" or "none") return null;
        if (mode == "days" && int.TryParse(form["leaseDays"], out var days) && days is >= 1 and <= 3650)
            return DateTimeOffset.UtcNow.AddDays(days);
        var utc = form["leaseUtc"].ToString();
        if (mode == "date" && utc.EndsWith('Z') && DateTimeOffset.TryParse(utc,
            System.Globalization.CultureInfo.InvariantCulture, System.Globalization.DateTimeStyles.RoundtripKind, out var end)) return end.ToUniversalTime();
        throw new InvalidOperationException("Choose a valid duration or an exact end date.");
    }
    private const string LoginForm = """
        <p>Sign in with your password. Passkeys are optional.</p>
        <form method="post" action="/account/login">
        <label>Username <input name="username" autocomplete="username" required></label>
        <label>Password <input name="password" type="password" autocomplete="current-password" required></label>
        CSRF_FIELD<button>Sign in</button></form>
        <button type="button" data-passkey="login">Sign in with a passkey</button>
        """;
    public static void MapAccountEndpoints(this WebApplication app)
    {
        app.MapGet("/account/login", (HttpContext http, IAntiforgery csrf) => Page(http, csrf,
            "Sign in", LoginForm));

        app.MapPost("/account/login", async (HttpContext http, IdentitySessions sessions, IAntiforgery csrf) =>
        {
            var form = await http.Request.ReadFormAsync();
            return await sessions.PasswordAsync(form["username"].ToString(), form["password"].ToString())
                ? Results.LocalRedirect(SafeContinuation(form["returnUrl"].ToString())
                    ? form["returnUrl"].ToString() : "/account") : Page(http, csrf, "Sign in",
                        "<p role=\"alert\">Sign-in failed.</p>"+LoginForm, 401, form["returnUrl"].ToString());
        }).RequireRateLimiting("signin");

        app.MapGet("/account", async (HttpContext http, IAntiforgery csrf, UserManager<AccessUser> users) =>
        {
            var user = (await users.GetUserAsync(http.User))!;
            var count = (await users.GetPasskeysAsync(user)).Count;
            var policy = http.RequestServices.GetRequiredService<IdentitySettings>();
            var expiry = policy.LeaseEnd(user) is { } deadline ? "<p class=\"notice\">Access lease ends <time data-local-date datetime=\""+deadline.ToUniversalTime().ToString("O")+"\">"+WebUtility.HtmlEncode(deadline.ToUniversalTime().ToString("u"))+"</time>. A human administrator must approve renewal.</p>" : "<p>No access-lease end date is set.</p>";
            return Page(http, csrf, "Account", $"""
                <p>Signed in as {WebUtility.HtmlEncode(user.UserName)}.</p>
                {(policy.IsAgent(user) ? "<p class=\"notice\">Agent account: vault access, account enrollment and lease renewal require a human administrator to sign in.</p>" : "")}
                {expiry}
                <p>Optional passkeys enrolled: {count}. Password sign-in remains available.</p>
                <button type="button" data-passkey="enroll" {(policy.IsAgent(user) ? "hidden" : "")}>Add a passkey</button>
                <form method="post" action="/account/logout">CSRF_FIELD<button>Sign out</button></form>
                <p><a href="/admin">Administration</a></p>
                <section {(policy.IsAgent(user) ? "hidden" : "")}><h2>Change password</h2>
                <form method="post" action="/account/password">CSRF_FIELD
                <label>Current password <input name="currentPassword" type="password" autocomplete="current-password" required></label>
                <label>New password <input name="newPassword" type="password" autocomplete="new-password" minlength="16" required></label>
                <label>Confirm new password <input name="confirmation" type="password" autocomplete="new-password" required></label>
                <button>Change password and sign out</button></form></section>
                """);
        }).RequireAuthorization();

        // A relying app can redirect here after the identity session has ended.
        // This GET never changes authentication state; live-session logout stays a protected POST.
        app.MapGet("/account/logout", (HttpContext http, IAntiforgery csrf) =>
            http.User.Identity?.IsAuthenticated == true
                ? Page(http, csrf, "Log out", "<p>Log out of your Home Access session?</p><form method=\"post\" action=\"/account/logout\">CSRF_FIELD<button>Log out</button></form>")
                : Page(http, csrf, "Signed out", "<p>No Home Access session is active.</p><p><a href=\"/account/login\">Sign in</a></p>"))
            .AllowAnonymous();

        app.MapPost("/account/logout", async (SignInManager<AccessUser> signIn, AccessDbContext db, HttpContext http) =>
        {
            var id = http.User.FindFirst(System.Security.Claims.ClaimTypes.NameIdentifier)!.Value;
            db.AuditEntries.Add(new() { ActorId = id, SubjectId = id, Action = "session.logout", Outcome = "authorized" });
            await db.SaveChangesAsync();
            await signIn.SignOutAsync();
            return Results.LocalRedirect("/account/login");
        }).RequireAuthorization();

        app.MapPost("/account/passkey/options", async (SignInManager<AccessUser> signIn) =>
            Results.Content(await signIn.MakePasskeyRequestOptionsAsync(null), "application/json"))
            .RequireRateLimiting("signin");
        app.MapPost("/account/passkey/login", async (HttpContext http, IdentitySessions sessions) =>
            await sessions.PasskeyAsync(await Body(http)) ? Results.Ok() : Results.Unauthorized())
            .RequireRateLimiting("signin");
        app.MapPost("/account/passkey/enroll/options", async (HttpContext http,
            UserManager<AccessUser> users, SignInManager<AccessUser> signIn) =>
        {
            if (!IdentitySessions.IsFresh(http.User)) return Results.Forbid();
            var user = (await users.GetUserAsync(http.User))!;
            if (http.RequestServices.GetRequiredService<IdentitySettings>().IsAgent(user)) return Results.Forbid();
            return Results.Content(await signIn.MakePasskeyCreationOptionsAsync(new() {
                Id = user.Id, Name = user.UserName!, DisplayName = user.UserName! }), "application/json");
        }).RequireAuthorization();
        app.MapPost("/account/passkey/enroll", async (HttpContext http,
            UserManager<AccessUser> users, IdentitySessions sessions) =>
        {
            if (!IdentitySessions.IsFresh(http.User)) return Results.Forbid();
            var user = (await users.GetUserAsync(http.User))!;
            return await sessions.AddPasskeyAsync(user, await Body(http)) ? Results.Ok() : Results.BadRequest();
        }).RequireAuthorization();

        app.MapGet("/admin", async (HttpContext http, UserManager<AccessUser> users, IAntiforgery csrf) =>
        {
            if (!await IsAdministrator(http, users)) return Results.Forbid();
            var records = await users.Users.OrderBy(x => x.Id).ToListAsync();
            var fresh = IdentitySessions.IsFresh(http.User);
            var actor = (await users.GetUserAsync(http.User))!;
            var policy = http.RequestServices.GetRequiredService<IdentitySettings>();
            var observed = new Dictionary<string,(bool Agent,bool Active,string Expiry)>();
            foreach (var record in records)
            {
                var claims = await users.GetClaimsAsync(record);
                var agent = policy.IsAgent(record) || claims.Any(c=>c.Type == "ha:kind" && c.Value == "agent");
                observed[record.Id] = (agent,await policy.IsActiveAsync(record,users) && !await users.IsLockedOutAsync(record),
                    policy.LeaseEnd(record)?.ToUniversalTime().ToString("u") ?? (agent ? "Missing lease" : "No end date"));
            }
            var rows = string.Join("", records.Select(x => $"<tr><td><strong>{WebUtility.HtmlEncode(x.UserName)}</strong><details><summary>Account ID</summary><code>{WebUtility.HtmlEncode(x.Id)}</code></details></td>"+
                $"<td>{(observed[x.Id].Agent ? "Agent" : "Human")}</td><td>{(observed[x.Id].Active ? "Active" : "Access blocked")}</td><td>{WebUtility.HtmlEncode(observed[x.Id].Expiry)}</td><td>"+
                (x.Id == actor.Id ? "Current account" : $"<form method=\"post\" action=\"/admin/account-state\">CSRF_FIELD"+
                 $"<input type=\"hidden\" name=\"subject\" value=\"{WebUtility.HtmlEncode(x.Id)}\">"+
                 $"<input type=\"hidden\" name=\"enabled\" value=\"{(!x.Enabled).ToString().ToLowerInvariant()}\">"+
                 $"<button {(fresh ? "" : "disabled")}>{(x.Enabled ? "Disable" : "Enable")}</button></form>")+"</td></tr>"));
            var human = !policy.IsAgent(actor);
            var enrollment = human && fresh ? """
                <h2>Add account</h2><form method="post" action="/admin/accounts">CSRF_FIELD
                <label>Account type<select name="kind"><option value="human">Human</option><option value="agent">Agent (lease required)</option></select></label><label>Username <input name="username" autocomplete="off" required maxlength="128"></label><fieldset class="lease-fields"><legend>Access lease</legend><label>Timing<select name="leaseMode"><option value="none">No end date (human only)</option><option value="days">Number of days from now</option><option value="date">Exact end date and time</option></select></label><label>Days<input name="leaseDays" type="number" min="1" max="3650" value="30"></label><label>End date and time (your local timezone)<input name="leaseLocal" type="datetime-local"></label><input name="leaseUtc" type="hidden"><p class="timezone-hint"></p></fieldset>
                <label>Initial password <input name="password" type="password" autocomplete="new-password" minlength="16" required></label>
                <label>Confirm password <input name="confirmation" type="password" autocomplete="new-password" required></label>
                <button>Create account</button></form>
                """ : "<p>Household enrollment requires a human administrator with a fresh sign-in.</p>";
            return Page(http, csrf, "Accounts", "<table><tr><th>Account</th><th>Kind</th><th>Status</th><th>Lease end (UTC)</th><th>Action</th></tr>"+
                rows+"</table>"+(human && fresh ? "<h2>Renew or change a lease</h2><form method=\"post\" action=\"/admin/lease\">CSRF_FIELD<label>Account<select name=\"subject\">"+string.Join("",records.Select(x=>"<option value=\""+WebUtility.HtmlEncode(x.Id)+"\">"+WebUtility.HtmlEncode(x.UserName)+"</option>"))+"</select></label>"+LeaseFields+"<p>Days start now. Saving invalidates existing identity sessions and stored tokens. Application permissions are unchanged; relying-app sessions may last until their next validation.</p><button>Save lease</button></form>" : "")+enrollment+"<p>Administrative changes require sign-in within five minutes. <a href=\"/account/login\">Sign in again</a> using your password. Administrator promotion and account recovery use the independent controller route.</p>");
        }).RequireAuthorization();
        app.MapPost("/admin/accounts", async (HttpContext http, UserManager<AccessUser> users,
            AccountProvisioner accounts) =>
        {
            var actor = await users.GetUserAsync(http.User);
            var policy = http.RequestServices.GetRequiredService<IdentitySettings>();
            if (actor is null || policy.IsAgent(actor) || !await IsAdministrator(http, users) || !IdentitySessions.IsFresh(http.User))
                return Results.Forbid();
            var form = await http.Request.ReadFormAsync();
            if (form["password"] != form["confirmation"]) return Results.BadRequest("Passwords must match.");
            try { await accounts.EnrollHouseholdAsync(actor.Id, form["username"].ToString(), form["password"].ToString(), form["kind"].ToString() is "agent" ? "agent" : "human", ReadLease(form)); }
            catch (InvalidOperationException) { return Results.BadRequest("Account not created. Use a unique username, matching passwords of at least 16 characters, and a valid future lease. Agents require a deadline."); }
            return Results.LocalRedirect("/admin");
        }).RequireAuthorization();
        app.MapPost("/account/password", async (HttpContext http, UserManager<AccessUser> users,
            AccountProvisioner accounts, SignInManager<AccessUser> signIn) =>
        {
            var actor = (await users.GetUserAsync(http.User))!;
            if (http.RequestServices.GetRequiredService<IdentitySettings>().IsAgent(actor)) return Results.Forbid();
            var form = await http.Request.ReadFormAsync();
            if (form["newPassword"] != form["confirmation"]) return Results.BadRequest("Passwords must match.");
            try { await accounts.ChangePasswordAsync(actor.Id, form["currentPassword"].ToString(), form["newPassword"].ToString()); }
            catch (InvalidOperationException) { return Results.BadRequest("Password change failed. Check your current password and the new password policy."); }
            await signIn.SignOutAsync();
            return Results.LocalRedirect("/account/login");
        }).RequireAuthorization().RequireRateLimiting("signin");
        app.MapPost("/admin/lease", async (HttpContext http, UserManager<AccessUser> users, AccountProvisioner accounts, SignInManager<AccessUser> signIn) =>
        {
            var actor = await users.GetUserAsync(http.User);
            var policy = http.RequestServices.GetRequiredService<IdentitySettings>();
            if (actor is null || policy.IsAgent(actor) || !await IsAdministrator(http, users) || !IdentitySessions.IsFresh(http.User)) return Results.Forbid();
            var form = await http.Request.ReadFormAsync();
            try { await accounts.SetLeaseAsync(actor.Id, form["subject"].ToString(), ReadLease(form)); }
            catch (InvalidOperationException) { return Results.BadRequest("Lease not changed. Choose a future end date; agents need a deadline and one human recovery administrator must remain permanent. Enable disabled accounts separately."); }
            if (form["subject"] == actor.Id) { await signIn.SignOutAsync(); return Results.LocalRedirect("/account/login?returnUrl=/admin"); }
            return Results.LocalRedirect("/admin");
        }).RequireAuthorization();
        app.MapPost("/admin/account-state", async (HttpContext http, UserManager<AccessUser> users,
            AccountProvisioner accounts) =>
        {
            if (!await IsAdministrator(http, users) || !IdentitySessions.IsFresh(http.User)) return Results.Forbid();
            var form = await http.Request.ReadFormAsync();
            if (!bool.TryParse(form["enabled"], out var enabled)) return Results.BadRequest();
            var actor = (await users.GetUserAsync(http.User))!;
            try { await accounts.SetEnabledAsync(actor.Id, form["subject"].ToString(), enabled); }
            catch (InvalidOperationException) { return Results.Conflict("The requested account change is not permitted."); }
            return Results.LocalRedirect("/admin");
        }).RequireAuthorization();
    }

    private static async Task<bool> IsAdministrator(HttpContext http, UserManager<AccessUser> users)
    {
        var user = await users.GetUserAsync(http.User);
        return user is not null && user.Enabled && !await users.IsLockedOutAsync(user) &&
            await users.IsInRoleAsync(user, AccessRoles.Administrator);
    }

    private static bool SafeContinuation(string value) => value is "/vault" or "/admin" or "/account" || value.StartsWith("/connect/authorize?", StringComparison.Ordinal);

    private static async Task<string> Body(HttpContext http)
    {
        using var reader = new StreamReader(http.Request.Body);
        return await reader.ReadToEndAsync();
    }

    internal static IResult Page(HttpContext http, IAntiforgery csrf, string title, string body, int status = 200, string? returnUrl = null)
    {
        var token = csrf.GetAndStoreTokens(http);
        var encoded = WebUtility.HtmlEncode(token.RequestToken);
        var name = http.User.Identity?.Name ?? "Signed in";
        var subject = http.User.FindFirst(System.Security.Claims.ClaimTypes.NameIdentifier)?.Value ?? "";
        var menu = http.User.Identity?.IsAuthenticated == true ? $"""
            <header class="account-bar"><a href="/account">Home Access</a><details class="account-menu">
            <summary aria-label="Account menu"><span class="account-avatar" aria-hidden="true">{WebUtility.HtmlEncode(System.Globalization.StringInfo.GetNextTextElement(name).ToUpperInvariant())}</span></summary>
            <div class="account-popover"><strong>{WebUtility.HtmlEncode(name)}</strong><span>Home Access account</span><code>{WebUtility.HtmlEncode(subject)}</code>
            <a href="/account">Home Access · Profile</a><form method="post" action="/account/logout"><input type="hidden" name="{token.FormFieldName}" value="{encoded}"><button>Log out</button></form></div></details></header>
            """ : "";
        var continuation = returnUrl ?? http.Request.Query["returnUrl"].ToString();
        if (SafeContinuation(continuation))
            body = body.Replace("CSRF_FIELD", "<input type=\"hidden\" name=\"returnUrl\" value=\""+
                WebUtility.HtmlEncode(continuation)+"\">CSRF_FIELD");
        body = body.Replace("CSRF_FIELD", $"<input type=\"hidden\" name=\"{token.FormFieldName}\" value=\"{encoded}\">");
        var navigation = http.User.Identity?.IsAuthenticated == true ? "<nav class=\"primary-nav\" aria-label=\"Main navigation\"><a href=\"/account\">Account</a>"+
            (http.RequestServices.GetRequiredService<IConfiguration>().GetValue<bool>("HomeAccess:VaultEnabled") && http.User.FindFirst("ha:kind")?.Value != "agent" ? "<a href=\"/vault\">Vault</a>" : "")+
            "<a href=\"/admin\">Administration</a></nav>" : "";
        foreach (var route in new[] { "/account", "/vault", "/admin" })
            if (http.Request.Path == route) navigation = navigation.Replace("href=\""+route+"\"", "aria-current=\"page\" href=\""+route+"\"");
        if (http.RequestServices.GetRequiredService<IConfiguration>().GetValue<bool>("HomeAccess:Maintenance"))
            body = "<p class=\"notice\" role=\"status\">Account and vault changes are paused for maintenance. Sign-in remains available.</p>"+body;
        return Results.Content($"""
            <!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
            <meta name="csrf-token" content="{encoded}"><title>{title} — Home Access</title>
            <link rel="stylesheet" href="/assets/account.css"><script src="/assets/password-tools.js" defer></script><script src="/assets/account.js" defer></script></head>
            <body>{menu}{navigation}<main><h1>{title}</h1>{body}<p id="status" role="status" aria-live="polite"></p>
            </main></body></html>
            """, "text/html", statusCode: status);
    }
}
