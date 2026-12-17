using OpenIddict.Abstractions;
using static OpenIddict.Abstractions.OpenIddictConstants;

namespace HomeAccess.Identity;

public sealed class ClientRegistration(IOpenIddictApplicationManager applications)
{
    public async Task<string[]> GetRedirectOriginsAsync()
    {
        var origins = new HashSet<string>(StringComparer.Ordinal);
        await foreach (var application in applications.ListAsync())
            foreach (var redirect in await applications.GetRedirectUrisAsync(application))
                if (Uri.TryCreate(redirect, UriKind.Absolute, out var uri) &&
                    (uri.Scheme == "https" || uri.Scheme == "http" && uri.IsLoopback))
                    origins.Add(uri.GetLeftPart(UriPartial.Authority));
        return [.. origins.Order(StringComparer.Ordinal)];
    }

    public async Task RegisterAsync(string clientId, string redirectUri, string? secret = null)
    {
        if (string.IsNullOrWhiteSpace(clientId) || clientId.Length > 100 ||
            !Uri.TryCreate(redirectUri, UriKind.Absolute, out var uri) || uri.Fragment.Length != 0 ||
            uri.UserInfo.Length != 0 || (uri.Scheme != "https" && !(uri.Scheme == "http" && uri.IsLoopback)))
            throw new InvalidOperationException("Specify a client ID and an exact HTTPS or loopback redirect URI.");
        if (await applications.FindByClientIdAsync(clientId) is not null)
            throw new InvalidOperationException("Client exists; registration never silently replaces its policy.");
        var descriptor = new OpenIddictApplicationDescriptor {
            ClientId = clientId, ClientSecret = secret, ClientType = secret is null ? ClientTypes.Public : ClientTypes.Confidential, ConsentType = ConsentTypes.Implicit,
            RedirectUris = { uri },
            Permissions = { Permissions.Endpoints.Authorization, Permissions.Endpoints.Token,
                Permissions.GrantTypes.AuthorizationCode, Permissions.ResponseTypes.Code, Permissions.Scopes.Profile },
            Requirements = { Requirements.Features.ProofKeyForCodeExchange }
        };
        if (secret is not null) descriptor.Permissions.Add(Permissions.GrantTypes.RefreshToken);
        await applications.CreateAsync(descriptor);
    }

    public async Task RegisterConfidentialAsync(string clientId, string redirectUri, string secret)
    {
        if (secret.Length < 32) throw new InvalidOperationException("Client secret must contain at least 32 characters.");
        if (await applications.FindByClientIdAsync(clientId) is { } existing)
        {
            if (await applications.GetClientTypeAsync(existing) != ClientTypes.Confidential ||
                !(await applications.GetRedirectUrisAsync(existing)).SequenceEqual([redirectUri]) ||
                !await applications.ValidateClientSecretAsync(existing, secret) ||
                !(await applications.GetPermissionsAsync(existing)).Contains(Permissions.GrantTypes.RefreshToken))
                throw new InvalidOperationException("Existing client policy or credential differs; explicit rotation is required.");
            return;
        }
        await RegisterAsync(clientId, redirectUri, secret);
    }
}
