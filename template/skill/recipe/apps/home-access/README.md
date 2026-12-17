# Home Access

The [human vault](docs/vault.md) stores encrypted logins, tokens, key material,
bounded secret files, secure notes and offline custody references, with
audited reveal, sharing and delete/restore. Account administration includes human
and agent leases; password generation and show/hide controls are available in forms.
Use [portable secrets and controller handoff](docs/portable-secrets.md) for selected
password-encrypted exports, standalone restoration and occasional migration import.

For human account enrollment, enable/disable controls and password changes, see
[account management](docs/account-management.md). Administrative writes require
a fresh human sign-in; initial administrator bootstrap and recovery remain explicit
controller operations.

Identity, bounded agent access and a shared secrets vault for a home cluster.
Owner: cluster operator. Source of truth: this application directory. Current state:
implemented **human identity, SSO, account leases and a human vault**, with identity
and vault explicitly enabled during setup. Autonomous agent operations and workload
secret delivery remain separate. Local development readiness remains 503.
Enrollment permits operator-only setup without protocol issuance; the explicit
Identity stage enables registered relying applications. Nexus and Headlamp have
separate access policies; see [deployment](docs/deployment.md) and
[Headlamp authorization](../../docs/headlamp.md).

## Implemented identity slice

- Explicit SQLite migrations for Identity, passkeys, OpenIddict and local audit.
- Controller-only operator/additional-administrator provisioning; fresh human admins
  enroll human/agent household accounts and renew leases. No public registration or
  first-visitor administration.
- Password sign-in, lockout, secure host-only sessions, CSRF and account boundaries.
- Framework passkey enrollment/assertion with required user verification and fixed
  origin. Password login is sufficient for administrator SSO and account changes;
  passkeys are optional. Sensitive writes require a sign-in within five minutes.
- Registered public clients using authorization code + S256 PKCE, discovery, JWKS,
  signed ID tokens and UserInfo. Confidential clients can renew through rotating refresh tokens. No client credentials or dynamic
  registration. Public client registration grants no platform role scope.
- Account disable/re-enable revokes sessions and stored tokens. Controller recovery
  replaces an exact administrator's password, removes passkeys and revokes sessions.

Optional passkey handlers are implemented; their browser acceptance remains
unverified and is not a requirement for password-based deployment. Default local HTTP scaffold mode
still exposes no authentication endpoints. Nothing here authorizes secret migration.

## Structure

`src/` owns runtime code; `tests/` holds native .NET and black-box checks; `tools/`
contains reusable check/setup/controller launch tooling. EF design tooling is a
separate development project, not a runtime dependency. `docs/` holds the durable
contracts. Follow the [shared application standard](../../docs/application-standard.md).

## Setup and local checks

From the repository root:

```bash
python apps/home-access/tools/setup-dotnet.py
python apps/home-access/tools/check.py
# Also query current NuGet advisories (network required):
python apps/home-access/tools/check.py --audit
```

Python 3 and Node.js are required. The setup installs a checksum-pinned SDK/runtime
under ignored app-local state, leaving system .NET untouched. Lockfiles and the
resolved licence inventory cover runtime, tests and design tools. See
[dependencies](docs/dependencies.md) and [testing](docs/testing.md).

For explicit local identity configuration, terminal-only provisioning and HTTPS
launch commands, follow [identity development](docs/identity-development.md).
Never supply passwords on a command line or in chat. No live bundle/credential store
is needed for development or tests.

## Project map

- [Architecture and decisions](docs/architecture.md)
- [Data model and lifecycle](docs/data-model.md)
- [Threat model](docs/threat-model.md)
- [Application integration contract](docs/integration.md)
- [Operations, release and recovery](docs/operations.md)
- [Testing](docs/testing.md)
- [Dependencies and licences](docs/dependencies.md)
- [Development instructions](AGENTS.md)

The vault is administrator-accessible shared storage. See [key custody and
recovery](docs/vault.md) before storing records. Existing credential/bundle migration
requires its own authorized inventory, verification and cutover.
