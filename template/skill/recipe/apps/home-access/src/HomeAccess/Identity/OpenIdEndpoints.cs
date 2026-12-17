using Microsoft.AspNetCore;
using System.Security.Claims;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Identity;
using Microsoft.IdentityModel.Tokens;
using OpenIddict.Abstractions;
using OpenIddict.Server.AspNetCore;
using OpenIddict.Validation.AspNetCore;
using static OpenIddict.Abstractions.OpenIddictConstants;

namespace HomeAccess.Identity;

public static class OpenIdEndpoints
{
    public static void AddAccessProtocols(this WebApplicationBuilder builder, IdentitySettings settings)
    {
        builder.Services.AddOpenIddict().AddServer(options =>
        {
            options.SetIssuer(settings.Origin);
            options.SetAuthorizationEndpointUris("/connect/authorize")
                .SetTokenEndpointUris("/connect/token").SetUserInfoEndpointUris("/connect/userinfo");
            options.AllowAuthorizationCodeFlow().RequireProofKeyForCodeExchange();
            options.AllowRefreshTokenFlow();
            options.Configure(configuration =>
            {
                configuration.PromptValues.Clear();
                configuration.PromptValues.UnionWith([PromptValues.Login, PromptValues.None]);
                configuration.CodeChallengeMethods.Clear();
                configuration.CodeChallengeMethods.Add(CodeChallengeMethods.Sha256);
            });
            options.RegisterScopes(Scopes.Profile, Scopes.Roles);
            options.SetAccessTokenLifetime(TimeSpan.FromMinutes(2));
            // Kubernetes validates ID tokens offline; bound residual access after revocation.
            options.SetIdentityTokenLifetime(TimeSpan.FromMinutes(2));
            options.SetAuthorizationCodeLifetime(TimeSpan.FromMinutes(1));
            options.SetRefreshTokenLifetime(TimeSpan.FromHours(4));
            options.AddSigningCertificate(PrivateState.LoadKey(settings, "signing"));
            options.AddEncryptionCertificate(PrivateState.LoadKey(settings, "encryption"));
            options.UseAspNetCore().EnableAuthorizationEndpointPassthrough()
                .EnableTokenEndpointPassthrough().EnableUserInfoEndpointPassthrough();
        }).AddValidation(options =>
        {
            options.UseLocalServer();
            options.UseAspNetCore();
            options.EnableTokenEntryValidation();
        });
    }

    public static void MapAccessProtocols(this WebApplication app)
    {
        app.MapGet("/connect/authorize", async (HttpContext http, UserManager<AccessUser> users, IdentitySettings settings) =>
        {
            var request = http.GetOpenIddictServerRequest()!;
            var cookie = await http.AuthenticateAsync(IdentityConstants.ApplicationScheme);
            var user = cookie.Succeeded ? await users.GetUserAsync(cookie.Principal!) : null;
            if (user is null || !await settings.IsActiveAsync(user,users) || await users.IsLockedOutAsync(user))
                return Login(http, request.HasPromptValue(PromptValues.None));
            var authTime = long.Parse(cookie.Principal!.FindFirstValue("auth_time")!, System.Globalization.CultureInfo.InvariantCulture);
            if (request.HasPromptValue(PromptValues.Login) || (request.MaxAge is { } maxAge &&
                (maxAge == 0 || DateTimeOffset.UtcNow.ToUnixTimeSeconds()-authTime > maxAge)))
                return Login(http, request.HasPromptValue(PromptValues.None));
            var identity = new ClaimsIdentity(TokenValidationParameters.DefaultAuthenticationType, Claims.Name, Claims.Role);
            identity.SetClaim(Claims.Subject, user.Id);
            identity.SetClaim(Claims.Name, user.UserName);
            identity.SetClaim(Claims.PreferredUsername, user.UserName);
            identity.SetClaim("ha:stamp", user.SecurityStamp);
            identity.SetClaim(Claims.AuthenticationTime, long.Parse(cookie.Principal!.FindFirstValue("auth_time")!, System.Globalization.CultureInfo.InvariantCulture));
            if (request.HasScope(Scopes.Roles)) identity.SetClaims(Claims.Role, [.. await users.GetRolesAsync(user)]);
            var principal = new ClaimsPrincipal(identity);
            principal.SetScopes(request.GetScopes());
            principal.SetResources("home-access");
            BoundAgentTokens(principal, user, settings);
            principal.SetDestinations(claim => claim.Type switch
            {
                Claims.Name or Claims.PreferredUsername when principal.HasScope(Scopes.Profile) => [Destinations.AccessToken, Destinations.IdentityToken],
                Claims.Role when principal.HasScope(Scopes.Roles) => [Destinations.AccessToken, Destinations.IdentityToken],
                Claims.AuthenticationTime => [Destinations.IdentityToken],
                _ => []
            });
            return Results.SignIn(principal!, authenticationScheme: OpenIddictServerAspNetCoreDefaults.AuthenticationScheme);
        });

        app.MapPost("/connect/token", async (HttpContext http, UserManager<AccessUser> users, IdentitySettings settings) =>
        {
            var result = await http.AuthenticateAsync(OpenIddictServerAspNetCoreDefaults.AuthenticationScheme);
            var principal = result.Principal;
            var user = principal is null ? null : await users.FindByIdAsync(principal.GetClaim(Claims.Subject)!);
            if (user is null || !await settings.IsActiveAsync(user,users) || await users.IsLockedOutAsync(user) ||
                principal!.GetClaim("ha:stamp") != user.SecurityStamp)
                return Results.Forbid(authenticationSchemes: [OpenIddictServerAspNetCoreDefaults.AuthenticationScheme],
                    properties: new AuthenticationProperties(new Dictionary<string, string?> {
                        [OpenIddictServerAspNetCoreConstants.Properties.Error] = Errors.InvalidGrant }));
            BoundAgentTokens(principal!, user, settings);
            return Results.SignIn(principal!, authenticationScheme: OpenIddictServerAspNetCoreDefaults.AuthenticationScheme);
        });

        app.MapGet("/connect/userinfo", async (HttpContext http, UserManager<AccessUser> users, IdentitySettings settings) =>
        {
            var user = await users.FindByIdAsync(http.User.GetClaim(Claims.Subject)!);
            if (user is null || !await settings.IsActiveAsync(user,users) || await users.IsLockedOutAsync(user)) return Results.Unauthorized();
            var data = new Dictionary<string, object> { [Claims.Subject] = user.Id };
            if (http.User.HasScope(Scopes.Profile))
            {
                data[Claims.Name] = user.UserName!;
                data[Claims.PreferredUsername] = user.UserName!;
            }
            return Results.Json(data);
        }).RequireAuthorization(new Microsoft.AspNetCore.Authorization.AuthorizationPolicyBuilder(
            OpenIddictValidationAspNetCoreDefaults.AuthenticationScheme).RequireAuthenticatedUser().Build());
    }

    private static void BoundAgentTokens(ClaimsPrincipal principal, AccessUser user, IdentitySettings settings)
    {

        principal.SetAccessTokenLifetime(settings.BoundLifetime(user,TimeSpan.FromMinutes(2)));
        principal.SetIdentityTokenLifetime(settings.BoundLifetime(user,TimeSpan.FromMinutes(2)));
        principal.SetRefreshTokenLifetime(settings.BoundLifetime(user,TimeSpan.FromHours(4)));
        principal.SetAuthorizationCodeLifetime(settings.BoundLifetime(user,TimeSpan.FromMinutes(1)));
    }

    private static IResult Login(HttpContext http, bool silent)
    {
        if (silent) return Results.Forbid(authenticationSchemes: [OpenIddictServerAspNetCoreDefaults.AuthenticationScheme],
            properties: new AuthenticationProperties(new Dictionary<string, string?> {
                [OpenIddictServerAspNetCoreConstants.Properties.Error] = Errors.LoginRequired }));
        var continuation = http.Request.Path+QueryString.Create(http.Request.Query
            .Where(item => item.Key != Parameters.Prompt && item.Key != Parameters.MaxAge)
            .SelectMany(item => item.Value.Select(value => new KeyValuePair<string, string?>(item.Key, value))));
        return Results.Redirect("/account/login?returnUrl="+Uri.EscapeDataString(continuation));
    }
}
