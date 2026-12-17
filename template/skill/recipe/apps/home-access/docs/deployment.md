# Restricted identity enrollment

This procedure stages identity setup, not production SSO. `Enrollment` enables
readiness only after schema availability; the response explicitly says
`productionSso: false`. Authorization/token handlers are not mapped. Vault APIs
are disabled in Enrollment; autonomous agent operations are not implemented.
Default local development remains loopback-only.
Do not attach relying applications or migrate secrets during this stage.

## Build and stage

For human vault installation set `home_access_vault_enabled=true` explicitly. The
initialization job then creates the separate wrapping key as well as schema. Do not
enable a new deployment for real records before matching encrypted recovery is
verified. Existing installations require the schema/key-custody upgrade sequence
in [vault operation](vault.md); the fresh-install entry point still refuses existing
state. `HomeAccess:Maintenance=true` pauses non-authentication POST operations while
allowing sign-in/SSO and health checks during a controlled upgrade.

1. Run `python apps/home-access/tools/check.py --audit`. Review and commit the
   source. `python apps/home-access/tools/build-container.py` requires a clean
   checkout and uses the pinned patched SDK plus digest-pinned official runtime
   in `tools/container.json`. It exports a Linux x64 archive without Docker or a
   registry. Ignored `.local/releases/<commit>/release.json` records its hash.
2. Resolve the intended inventory, control node, backup-drive UUID and pinned SSH
   identity. Supply explicit site variables to `bootstrap/home-access/home-access.yml`:
   `home_access_archive` (controller path), `home_access_archive_sha256`,
   `home_access_release_short` (12 hex),
   `home_access_image` (imported immutable digest reference), `home_access_origin`,
   `home_access_host`, `home_access_proxy_networks` (comma-separated actual proxy
   source CIDRs), and `home_access_operator_networks` (individual operator CIDRs).
   Keep site values and receipts in `.operations/`, not this reusable guide.
3. Import the verified archive on the owning control host with
   `k3s ctr images import --digests`; resolve its **manifest** digest from containerd,
   not a CRI image-config ID. Use `docker.io/library/home-access@sha256:…` and
   `imagePullPolicy: Never`. Archive transport stays on the pinned management route.
4. The initial-install playbook validates the API objects, creates a dedicated PVC,
   runs explicit initialization, then starts the unprivileged service. It refuses
   existing state rather than treating an upgrade as a fresh installation. Preserve
   the PVC after a partial failure; inspect it before a controlled retry. Never
   delete/recreate state to make a deployment pass.
5. Before account creation, run `bootstrap/home-access/home-access-backup.yml` with the same
   image/origin. It installs an hourly encrypted snapshot and isolated restore drill
   using the existing Restic credential and verified backup mount. Require the first
   successful `/var/lib/home-access-backup/status.json` receipt. Logs use the existing
   retained container/journal collector; verify arrival in private Loki.
   Run `tools/verify-enrollment.py` on the owning control host through the pinned
   controller to verify deployment bounds, setup readiness, absent ingress, a fresh
   restore receipt and retained Loki entries without displaying private logs.

The service has no ingress at this point. It runs as UID/GID 1654, with a read-only
root, no service-account token, dropped capabilities, bounded resources and an
ingress/egress NetworkPolicy. State directories require owner-only permissions.
SQLite and signing/session keys stay on the private PVC. The public TLS chain is
the existing platform wildcard; no CA signing key is needed.

## Operator input and restricted HTTPS

Open exactly one protected interactive controller terminal. Run the pinned container
command through `kubectl exec -it deployment/home-access -- dotnet /app/HomeAccess.dll
--operation bootstrap-operator --subject <explicit-UUID>`. Explain that it requests
the new Home Access username, then E to enter and confirm a password of at least
16 characters or G to generate and show one immediately. Save the generated
password before pressing Enter. Keep the terminal private and unrecorded.
Use a distinct master password. Never pass the password in arguments or chat.
Escape cancels before provisioning. Verify the audit/account outcome without
printing credential material. Back up again after enrollment.

`tools/controller-remote.py --inventory <file> --operation bootstrap-operator
--subject <UUID>` provides this interactive command from a Linux controller. It
resolves the sole inventory control host, retains pinned SSH arguments and uses
the existing agent; it never unlocks a credential store or accepts a password
argument. The same tool supports explicit household/admin enrollment and recovery.

Only then apply `deploy/enrollment-ingress.yaml.j2`, rendered with an explicit
operator source-IP allowlist. It uses existing platform TLS. Verify the allowlist
from an allowed and denied source, fixed Host/origin checks, trusted forwarded HTTPS,
and rejection of forwarded headers from untrusted sources. Forwarding trusts one
hop and configured networks; it does not trust a forwarded Host. Stable operator
addressing is required while this restriction is in place.

Source-IP restrictions require ingress to preserve actual client addresses.
The platform-owned Traefik HelmChartConfig uses `externalTrafficPolicy: Local`
and places its pod on the reserved ingress/control node. Verify the observed
client address and both allowed and denied clients; never permit a NAT gateway
address as a substitute for the operator address. See
`bootstrap/fleet/platform-security.yml` and `docs/security-maintenance.md`.

The existing controller SSH/sudo route stays independent of Home Access, its
network allowlist and its SSO sessions. Preserve and verify it after ingress or
identity changes. This host-admin route can deploy/recover identity state and is
not a restricted autonomous-agent identity. Future bounded agents use distinct
credentials and grants; developing those controls must not silently revoke the
operator-authorized controller route.

Verify password sign-in and administrator access with the operator in a real
browser. Passwords are sufficient for account-state writes and administrator SSO;
sensitive writes require sign-in within five minutes. Passkeys remain optional,
with no authenticator enrollment or device-count requirement for deployment.
Preserve independent controller access throughout.

## Recovery and activation boundaries

Typed records and portable transfer add the `PortableVault` migration. Upgrade
under a write gate with a verified pre-change encrypted snapshot, run the new
image's `initialize-vault`, verify the new schema and encrypted snapshot restore,
then reopen writes. Do not downgrade to an image that cannot preserve typed record
payloads/import receipts after new writes. Portable record exports do not replace
the matching database/key snapshot. Controller export setup is documented in
[portable secrets](portable-secrets.md); age is not a service-image dependency.

The hourly backup briefly stops the identity pod so database/key state is coherent,
then restarts it before encrypted USB upload. Restic verifies authenticated data on
restore; a non-networked, non-root pinned container checks restored migrations,
encrypted session-key decryption and signing-key use. Scratch state is protected
and removed afterwards. A persistent pause marker and service stop hook resume the
pod after interrupted backup. Inspect `systemctl status home-access-backup` and its
private receipt; a stale receipt is not a successful current backup.

This is not offsite recovery and does not restore live authentication, reconcile
revocations, invalidate old sessions or rotate signing keys. Live restore and
schema upgrades require an explicit reviewed procedure and pre-change backup.
Do not promote this staging manifest into an upgrade tool. Preserve encrypted
snapshots; never automatically prune identity recovery history during setup.

## Controlled integration qualification

An operator-designated isolated site with synthetic accounts/data may activate
the explicit `Identity` stage to test the vault and registered relying clients.
Set `home_access_operator_only=true` explicitly when rendering its ingress,
including after `home_access_identity_enabled=true`. The source restriction is
independent of application stage; activating Identity must not silently remove
the controlled site's operator allowlist. Keep the chosen operator CIDRs in site
configuration and verify rendered middleware before applying. Legacy general-use
rendering retains its existing default; that default is not the controlled test
profile. The flag changes ingress restriction only, not runtime activation or
release qualification.
Keep the operator source-IP restriction, trusted-proxy checks and private backend
policies in place. Allow only the intended test clients and exact redirects;
verify denied sources and subjects as well as successful authentication. Retain
independent pinned SSH administration and a verified matching database/key backup
before activation or writing test records. Enrollment itself still issues no
protocol tokens and must not be used as an SSO stage.

This controlled activation is part of gathering evidence, not general deployment
acceptance. Record application functionality separately from incomplete release
gates. Do not import real credentials, expand ingress to a household or claim
production qualification from a successful isolated sign-in. Keep blockers visible
and preserve recovery; if a security prerequisite fails, stop the affected test.

General SSO still requires tested key rotation, independent recovery/restore,
password browser acceptance, confidential-client/Grafana integration, measured
resource use, actual metric/trace delivery and Nexus integration. Logs/audit alone
are not full observability. Verify each selected integration before handoff. No real secrets bundle is opened by this procedure.
