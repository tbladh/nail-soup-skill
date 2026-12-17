# Testing

Vault tests exercise encrypted SQLite/WAL, cross-user denial, read/edit revocation,
optimistic revisions, delete/restore, AEAD tampering and record-binding rejection,
missing-key refusal, audit-failure release denial and original-schema upgrades.
Lease tests cover human approval, agent self-renewal denial, cookie invalidation,
deadline enforcement and permanent recovery-admin protection. Node tests check
password-generator bounds and cryptographic-source requirements. Real-browser UX
checks and actual encrypted backup/restore remain separate release acceptance.

Run `python apps/home-access/tools/setup-dotnet.py` once, then
`python apps/home-access/tools/check.py` from the repository root. From the project,
use `python tools/check.py`. Prerequisites: Python 3 and Node.js. The reviewed SDK
is installed locally with SHA-512 verification, leaving system .NET untouched.

The runner restores locked packages, builds the native solution, verifies the
resolved licence inventory, runs native .NET tests, runs real-process disabled-mode
checks and checks browser JavaScript syntax. No site credentials or cluster access
are required. Use `--audit` to query current NuGet advisories with network access;
it fails when resolved packages have reported advisories. This does not establish
runtime/OS freshness or complete security coverage.

## Native identity/protocol tests

`tests/HomeAccess.Tests` uses real ASP.NET Core hosting, Identity/OpenIddict and
SQLite migrations against unique synthetic state directories, plus synthetic users
and registered clients. Test cases exercise schema consistency, passkey-table
presence, one-time bootstrap, audit rollback, household/admin boundaries, cookie
revocation, last-administrator protection, lockout, exact controller recovery and
safe initialization/key custody. Protocol cases cover S256 PKCE, exact redirects,
code replay, nonce/signature/issuer/audience validation, scope restrictions,
silent-login behaviour and revoked tokens after disable/re-enable.

These tests do not fake a successful authenticator ceremony or claim two physical
independent authenticators. Browser enrollment/assertion and authenticator
recovery/revocation remain acceptance work for optional passkey use; they do not
block password-based LAN access. Test clients
are synthetic first-party clients, not evidence of Grafana adoption.

Enrollment tests exercise setup-only readiness, disabled protocol issuance,
rejection of absent/default-route proxy trust, and explicit trusted/untrusted
connection addresses. A forwarded HTTPS header from an untrusted source is rejected.
Live `tools/verify-enrollment.py` is an explicit control-host check; the encrypted
backup service additionally runs the pinned app against restored synthetic/identity
state with no network. These do not qualify metric/trace coverage or live recovery.

## Disabled-mode and application lifecycle checks

`tests/test_scaffold.py` launches a real Kestrel process on an OS-assigned loopback
port and stops it after testing, including failure. It checks liveness, deliberate
not-ready status and absence of identity/secret endpoints with identity disabled.
These are exposure smoke tests, not vault, agent-policy, backup or production tests.

For schema changes, restore the pinned `dotnet-ef` tool using the local SDK and use:

```bash
dotnet tool restore
dotnet ef migrations add <name> --project src/HomeAccess --startup-project tools/HomeAccess.Design --output-dir Persistence/Migrations
```

The design project uses an in-memory design-time context and identical Identity
schema configuration; it requires no real account, database or key file. Generated
migrations/snapshots are maintained source; dated test receipts belong in ignored
`.operations/`. Verify release and restore using the operating and recovery procedures.

Portable-format checks run through the same check entry point. On Linux/WSL with
age installed, `python3 -B -m unittest discover -s tests -p test_vault_portable.py -v`
also exercises real passphrase encryption/decryption, tamper rejection and exact
private-file restoration through a synthetic terminal. Windows checks skip those
two Linux-specific cases; run them in WSL before release. No test opens an existing
bundle or credential store. Native transfer tests cover typed payload/dependency
round trips, import idempotency/newer-version gating, preservation of local edits,
role/fresh-auth/CSRF boundaries, encrypted SQLite/WAL and audit failure rollback.
