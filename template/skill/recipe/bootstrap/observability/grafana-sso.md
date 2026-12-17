# Grafana with Home Access

## Result and prerequisites

Grafana redirects to the selected Home Access issuer. An explicitly admitted human
receives the configured Viewer, Editor or organization Admin role. Unlisted subjects
receive no application role; agents must not be added to this human admission list.
Grafana server administration remains a separate native recovery credential.

The controller needs pinned host access, working Grafana and Home Access identity
services, trusted HTTPS/DNS, and configured encrypted backup services with a
verified backup disk. This integration does not provision these prerequisites or
alter the issuer ingress. Choose exact issuer ingress addresses and verify them
against DNS. Supply only the public issuer CA, never its signing key.
The mounted CA configures both the OAuth transport and the pod's Go certificate
directory search path: Grafana's separate JWKS fetch must also validate the issuer
certificate. Existing system certificate directories remain available; verification
and ID-token signature checks stay enabled.

Copy `config/grafana-sso.example.json` into private site configuration. Replace
every example origin/address and placeholder subject. Resolve subjects from Home
Access Administration; usernames/email are not stable admission keys. Review roles.

## Install or reconcile

From the recipe checkout, with the controller inventory and SSH agent selected:

```sh
ansible-playbook -i PRIVATE_INVENTORY bootstrap/observability/grafana-sso.yml \
  -e grafana_sso_config=ABSOLUTE_PRIVATE_POLICY_PATH \
  -e grafana_sso_ca_file=ABSOLUTE_PUBLIC_CA_PATH
```

The playbook verifies the backup mount, snapshots identity and Grafana, prepares
an exact-callback confidential PKCE client, backs up the matching identity/client
state, renders and server-dry-runs only Grafana, replaces that pod, checks native
recovery/provider/anonymous denial, reconciles changed subject sessions, and
snapshots applied Grafana state. Sibling telemetry has independent lifecycles.
Snapshot checks briefly stop their service; schedule around active use.

The credential stays in root-only `/etc/home-grafana-sso/credentials.json` and the
namespace-scoped `grafana-oidc` Secret. Repeating preparation verifies the existing
binding and delivery value; it does not rotate them. Missing custody for an
existing registration requires recovery. The pod records the actual Secret version
to trigger replacement when delivery changes. Issuer changes need a separately
reviewed identity/account migration.

Routine `component-update.yml` and `observability.yml` runs require the same
policy/public CA when SSO is installed and refuse silent native-only downgrade.
Use `grafana-sso.yml` for client preparation and policy changes.

## Authorization and session limits

The issuer/subject pair establishes identity; Grafana's local login uses the
subject UUID. A synthetic `subject@home-access.invalid` field satisfies Grafana's
email requirement; it is not deliverable or an account-link key. Insecure email
lookup and delegated server-administrator roles are disabled. Keep the issuer
fixed for the lifetime of those linked accounts.

Grafana synchronizes organization roles at login. Changing configuration alone
does not withdraw a local session. The post-apply check logs out exact previously
admitted users whose role changed or was removed. It refuses to touch unexpected
native/global administrators; failed reconciliation with affected users stops
Grafana rather than retaining stale authority. The independent host controller
remains available. Never recover by silently restoring revoked authority.

Refresh tokens and access-token expiry checks are enabled. Home Access disable,
lease expiry and renewal revoke identity state, but their effect on an open
Grafana session must be measured against the deployed version. Do not promise
immediate revocation or a specific bound from configuration alone. Native accounts
remain independent of Home Access leases; retain only deliberately authorized
native recovery/operator accounts.

## Acceptance and recovery

The provisioned infrastructure overview is the organization home dashboard when
no organization home has been selected. New native/SSO users inherit that default;
existing organization choices, personal overrides, themes and timezones are kept.
A new SSO user may otherwise see Grafana's generic home rather than an older local
user's saved start page. Compare the direct dashboard and role before replacing
content. For default scope and first-login checks, see
[service sign-in guidance](../home-access/service-sso.md#grafana-starting-views).

Configuration checks are not SSO acceptance. Verify a fresh private-browser login,
expected role, actual dashboard query, denied unlisted human/agent, token refresh,
account disable/expiry/renewal against an existing session, removed/reduced
application admission, and pod replacement retaining credentials. Record measured
revocation bounds using the [acceptance matrix](../../docs/installation-verification.md).

For native recovery, open `/login?disableAutoLogin=true` over the trusted Grafana
origin. Verify the form and native administrator before relying on it. Preserve
previous Deployment/ConfigMap and identity/Grafana recovery snapshots before
enabling SSO. A failed first enable can restore native resources without reverting
the database or replacing its encryption secret. For an existing policy failure,
determine whether access was being revoked before restoring old authority.
Recover matching identity registration, delivery credential and Grafana
database/configuration together; reconcile revocations before resuming access.
Scratch restore checks do not establish independently booted recovery.

See [Generic OAuth configuration](https://grafana.com/docs/grafana/latest/setup-grafana/configure-access/configure-authentication/generic-oauth/)
and the [administrator logout API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/api-legacy/admin/).
