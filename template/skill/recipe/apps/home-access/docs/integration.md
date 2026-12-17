# Application integration contract

The identity service implements discovery/JWKS, code + S256 PKCE, UserInfo and
pre-registered public/confidential clients. Human vault operations are separately
enabled and authorized. Workload secret delivery, delegated agent vault access and
automatic consumer credential rotation remain outside that surface. See
`identity-development.md` for protocol/deployment gates and
[Grafana integration](../../../bootstrap/observability/grafana-sso.md) for its
application-owned admission, native recovery and session checks.

## Human sign-in and local authorization

Use framework OIDC middleware, discovery and JWKS, authorization code + PKCE, exact
registered redirects, state/nonce validation and HTTPS. Validate issuer, audience,
signature and token lifetime. Do not accept an ID token as an API access token.
Never share parent-domain cookies across applications. A backend-for-frontend can
keep browser tokens out of JavaScript for applications that support that layout.

The identity service supplies a stable subject and approved identity claims.
Applications link `(iss, sub)` to their own user record and own application roles,
profiles, memberships and preferences. Email is not an immutable identifier.
Configure the operator's exact SSO identity as initial application administrator;
never appoint the first visitor. Household membership does not grant application
administration. Apps cannot mint platform claims or administer unrelated clients.

Document local session lifetime and what central logout/disable actually revokes;
SSO revocation alone may leave a local application session valid. Sensitive actions
need a bounded current authorization check or explicit step-up. Register platform
role mappings separately from an app's local roles.

## Services and agents

Use separate OAuth clients per service/purpose with audience-restricted access
tokens. Prefer standard asymmetric client authentication where supported. Rotate
credentials with a defined overlap and revoke old credentials. No shared household
login, administrator token or cluster-admin kubeconfig for automation.

Agent calls additionally require current approval ID/revision, target/operation
authorization, quota and deadline checks. Local gateway validation checks current
state; remote protected APIs use introspection/current policy checks. A signed JWT
alone is insufficient for immediate suspension. Fail closed if policy state cannot
be established. Every external side effect gets attempt/outcome correlation.

## Vault consumption

Use opaque record/version references and explicit per-record read permission;
never put values in claims, manifests, URLs, logs or metrics. Proposed APIs separate
metadata listing, step-up human reveal and workload retrieval; no unprotected
generic CRUD endpoint. All enforce current state, ACL and audit, including historical
versions. Paginate only authorized records. Return generic denial/not-found results
that do not disclose the existence of another user's record.

Prefer read-only mounted protected files or explicit startup retrieval over environment
variables when supported. Define refresh, outage and target-rotation behaviour per
consumer; a running app may retain an already delivered value. Secret revocation
cannot erase copies. Never mirror the vault wholesale into Kubernetes Secrets.

## Developer deliverables before adoption

Publish OIDC configuration examples, a household-role sample, a service-client sample,
API/OpenAPI documentation and synthetic fixtures. Integration inputs: issuer,
client ID, redirect URIs, API audiences/scopes and protected credential references.
No proprietary sign-in SDK required. App sources own their authorization checks,
instrumentation and dashboards. Follow the platform's
[observability contract](../../../docs/application-observability.md) and
[deployment guide](../../../DEPLOYMENT.md).

Use portable parameters for domain, origins, controller paths, fleet and storage.
Examples must work without the original household's identities, DNS names or keys.
