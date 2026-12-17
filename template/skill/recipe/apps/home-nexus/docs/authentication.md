# Home Access login

Nexus pages, browser assets and all observation APIs require a Home Access session.
The login proxy is a cohesive Nexus sidecar, pinned in
`config/nexus-auth-proxy.json` (OAuth2 Proxy, MIT). It uses OIDC authorization code
with S256 PKCE, a confidential client, exact callback, signed ID-token validation,
nonce/state checks and secure host-only encrypted cookies. Password login is sufficient.

Copy `config/nexus-access.example.json` into the site's private operations directory,
set the actual issuer/origin and exact allowed subject, and pass its controller path
as `nexus_access_config` to `bootstrap/nexus/nexus-ui.yml`. The source of that subject is
the explicitly provisioned Home Access account, never the first visitor, username,
email or a role wildcard. The default policy allows only the operator. An explicitly approved temporary
agent can additionally have agentSubject and agentExpiresAt; its issuer enforces
the absolute expiry described in apps/home-access/docs/temporary-agent.md. Additional
users require an explicit policy change; public registration remains unavailable.

The proxy's email-claim setting deliberately points to the immutable OIDC `sub`.
Its exact-value allowlist contains that subject only, with no email-domain wildcard.
This is an adapter for the proxy's allowlist, not a declaration that subjects are
email addresses. Issuer is independently pinned and validated with the platform CA.
Access tokens/identity headers are not passed upstream or placed in browser storage.

The only exposed pod port is the login proxy. nginx and the observation backend
bind to loopback; a direct Service or pod request cannot bypass login to read them.
Health endpoints expose no observations. Legacy names remain protected; the
registered callback and session origin are the canonical HTTPS Nexus name.

## Credentials and recovery

`bootstrap/nexus/nexus-sso.py` runs on the control host with an explicit access policy.
It verifies the operator and any explicitly approved expiring agent, registers/verifies the exact client,
and supplies generated credentials over protected stdin. It preserves existing
credentials and refuses conflicting client settings. Values are never logged.
The root-only `/etc/home-nexus-sso/credentials.json` is projected as Kubernetes
Secret `platform-system/home-nexus-sso`; only the login container mounts it.
The Home Access encrypted backup includes this recovery file and verifies the
restored copy. Recovery must restore it with the matching identity state; rerunning
the helper reconstructs the Kubernetes Secret. No old bundle is opened or retired.

Cookie/session keys and client secrets require deliberate rotation followed by
proxy restart and fresh login. Cookie-secret rotation invalidates Nexus sessions.
Home Access account disable/recovery revokes stored tokens. Proxy refresh is
configured every minute, so revocation reaches an active Nexus session at its next
refresh, not instantaneously. Authentication-backend outages fail closed at renewal.
No agent can approve itself through this login flow.

## Management and verification

SSH/sudo remains independent of SSO. The host overview collector reads the fixed
loopback snapshot through `kubectl exec`; the review model receives no execution
tools or human cookies. This is a trusted host backend, not an anonymous LAN API.
Keep the host-installed collector source current when changing this boundary.

Run `tools/verify.py --expect-login` against canonical and legacy HTTPS origins.
Anonymous pages/assets/APIs and forged authentication headers must not expose data.
Run the full backend verifier from inside the Nexus pod against loopback through
the pinned management route. Verify live master login, callback, signed session,
API reads and rejection of other subjects. Local protocol tests alone are not proof
that the browser/proxy/issuer combination interoperates. Preserve the independent
CA download and controller route during cutover. No public reader bypass is supported.

Sources: [OAuth2 Proxy](https://oauth2-proxy.github.io/oauth2-proxy/configuration/overview/),
[Microsoft OIDC guidance](https://learn.microsoft.com/aspnet/core/security/authentication/configure-oidc-web-authentication).
