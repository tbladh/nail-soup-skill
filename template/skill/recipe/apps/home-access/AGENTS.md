# Home Access development

Follow the [shared application standard](../../docs/application-standard.md).
Read `README.md`, `docs/architecture.md`, `docs/data-model.md`,
`docs/threat-model.md` before implementing a feature. Root operating,
secret-handling and publication instructions apply. This project is explicitly
authorized to live in this repository under `apps/`.

## Non-negotiable boundaries

- Password login is sufficient for household and administrator access, including
  SSO and account-state writes. Keep passkeys optional; never add a mandatory MFA
  or authenticator-count gate. Fresh sign-in checks accept password authentication.
- Use ASP.NET Core Identity and OpenIddict for human authentication and protocol
  handling. Do not implement OAuth, OIDC, WebAuthn or cryptographic primitives.
- Identity is disabled by default. Local development stays loopback-bound and
  not-ready. The explicit Enrollment stage permits operator-only setup behind
  trusted TLS proxies; its readiness means enrollment availability, never general
  SSO qualification. No protocol issuance in Enrollment. The explicit Identity
  stage activates human SSO with the same trusted-proxy checks. The human vault is
  separately enabled after explicit key initialization and verified recovery.
  Do not claim machine-secret delivery, automatic rotation or agent vault access.
  Scope backup and telemetry claims to actual verification. Actual
  authenticator/browser acceptance is separate from framework-handler/native tests.
- Distinguish human, service and agent principals. Only explicit platform
  administrators have vault-wide authority. Application administrators cannot
  grant platform roles, alter other applications' claims or bypass vault grants.
- Link application users with issuer + subject, never email. Bootstrap the exact
  configured operator identity; never grant administration to the first visitor.
- Authorize every resource operation server-side, deny by default, protect record
  metadata as well as payloads, and check current principal/grant state. Never put
  secret values in claims, URLs, telemetry, exception details, fixtures or reports.
- Agent grants expire by a deterministic check on each operation. Fail closed if
  current authorization cannot be established. Agents cannot approve themselves,
  extend deadlines, delegate, create replacement identities or change their policy.
- Human administrators manage leases with fresh sign-in. Persisted leases govern
  sign-in, cookies and protocol-token bounds. Renewal revokes old sessions and stored
  tokens. Keep a permanent human recovery administrator. Legacy configured agent
  deadlines are fallback only until an explicit human adopts the lease into
  persistence; redeployment must not silently overwrite an approved renewal.
- Human reapproval requires fresh user verification. Prefer mediated operations
  over revealing reusable credentials. Approval expiry cannot retract a disclosed
  secret or undo an executed operation.
- Use validated typed payloads: login credential, token, secure note, bounded key
  material/secret file, and payload-free offline custody reference. Keep portable
  import/export separate from database backup and workload delivery. No generic
  scripting/policy language, executable restore instructions or arbitrary commands.
- Use authenticated encryption from established libraries, random nonces and
  versioned key IDs; protect keys separately. Secret contents must never reach
  SQLite plaintext, migrations, temporary files or application logs. SSO password
  verifiers belong to Identity, not recoverable vault records.
- The operator can access all shared records. This is not a personal zero-knowledge
  vault. Root host/application compromise is outside that encryption guarantee.
- Keep CA signing keys and the vault/identity bootstrap recovery route independent
  of this service. Do not migrate existing credentials or CA keys automatically.
- Preserve the existing controller SSH/sudo administration route during delivery.
  It must work without Home Access or an SSO session. Current host administration
  is distinct from future bounded agent identities; do not silently replace it
  with an expiring agent lease or remove it while developing access controls.
- All secret-bearing records currently in the bundle are in migration scope, with
  lossless recovery and explicit offline custody for CA signing material. Follow
  `docs/portable-secrets.md`. Stop and ask the operator for access before opening a
  real bundle or credential store. Explain the protected terminal prompt; never
  request secret values in chat. Planning and synthetic development need no access.
- Make setup portable to another household: configurable origins, identities,
  inventory and paths; synthetic examples; no original operator bootstrap defaults.
- Backend checks establish observed state. Human declarations and agent summaries
  carry provenance and cannot certify credential rotation, revocation or health.

## Delivery discipline

- Keep runtime code in `src/`, tests in `tests/`, reusable development tools in
  `tools/` and durable contracts in `docs/`. Run `python tools/check.py`; see
  `docs/testing.md`. It covers identity, human vault authorization/encryption and
  lease enforcement; full hardware/bootstrap recovery is separate acceptance.

- Keep local development loopback-bound. Follow `docs/deployment.md` for restricted
  enrollment and verify authentication, authorization and recovery before exposure.
- Pin reviewed dependencies and runtime SDK, lock resolved packages, review
  transitive licences and advisories, and keep a dependency inventory. Use supported
  runtime releases; a smaller deployment still needs maintenance.
- Test cross-user access denial, expiry/revocation, administrator boundaries,
  concurrency, audit failure and recovery. Use synthetic secrets only. Verify
  structured log/metric/trace arrival before deployment using the platform contract.
- Keep release and migration procedures with this application. Shared platform
  resources belong to the owning platform playbook. Do not deploy from this
  service for general use until the release gates and recovery checks are met.
- Update the Nexus only when a real deployment introduces the service. Planning
  documents must never make an undeployed service look healthy or discoverable.
