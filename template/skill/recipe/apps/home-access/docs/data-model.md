# Data model, lifecycle and provenance

Vault/service/agent contract. Human identity persistence is implemented
using ASP.NET Core Identity schema version 3 plus `AccessUser.Enabled/CreatedAt`,
OpenIddict stores and a deliberately small `AuditEntry` model. Migrations live in
`src/HomeAccess/Persistence/Migrations`; they are authoritative for current schema. All timestamps are UTC
instants, identifiers are opaque stable IDs, and updates use a revision/ETag to
reject lost updates. UI labels are not primary keys. Do not index secret contents.

Current human-vault persistence implements credential/secure-note records, encrypted
titles/usernames/website/payloads, per-version envelope encryption, explicit read/edit
grants, owner/admin access management, revision checks and soft delete/restore.
Lease kind/deadline are persisted on human/agent accounts. Detailed target validity,
certificate parsing, scheduled reminders, permanent purge and machine-delivery
metadata below are broader contracts, not fields/features claimed by this increment.

## Principals and application ownership

`Principal`: ID, kind (human/service/agent), display name, owner, enabled/disabled
state, created/changed timestamps. Human identities use issuer + subject. Client
credentials and public keys have independent IDs, validity and revocation history.
Store human authentication state using Identity's schema, never recoverable
passwords. Record who changed roles and why.

`ApplicationRegistration`: client ID, owner, audience, exact redirect/logout URIs,
permitted flows/scopes and credential references. No arbitrary client registration.
Application-local permissions remain local; they cannot modify platform roles.

## Implemented typed payloads

1. `credential`: login password, optional username/website and notes.
2. `token`: opaque secret value and optional notes.
3. `secure-note`: human-readable UTF-8 text; no executable HTML/Markdown.
4. `key-material`: bounded exact bytes with encoding/format, basename and optional
   unlocking-record dependency.
5. `secret-file`: bounded exact bytes for secret-bearing recovery documents/files.
6. `offline-reference`: custody reference only, with no secret payload online.

The encrypted payload retains common fields for existing records, with strict
per-kind validation. Optional context supplies cluster ID/purpose. The portable
format and size limits are in [portable secrets](portable-secrets.md). Store identity
and source-to-local import receipts persist in dedicated tables; receipts contain
IDs/revisions only, no plaintext secret-derived content hashes. No users/grants or
foreign authority are imported. Existing encrypted versions remain readable.

Keep the two shapes distinct from `semanticType`: login, api-token, ssh-private-key,
tls-private-key, certificate, certificate-chain, recovery-code, encryption-key,
signing-key, wifi-credential or generic-note. This supports validation and lifecycle
display without adding a separate entity type for every technology. Reject unknown
types unless explicitly introduced by a reviewed format update. General attachments
are outside scope; key/secret-file records are bounded and never executable.

## Record metadata

| Field | Requirement and purpose |
| --- | --- |
| `id`, `schemaVersion`, `revision` | Required stable identity, format and concurrency |
| `subject`, `description` | Required title, optional explanation; encrypted and access-controlled |
| `payloadKind`, `semanticType` | Required shape and validation/lifecycle category |
| `ownerPrincipalId` | Required accountable human; cannot silently become orphaned |
| `createdAt/By`, `updatedAt/By` | Required backend-written provenance |
| `lifecycleState` | Active, retired, compromised or deleted; expiry is derived separately |
| `environment`, `serviceRef`, `tags` | Optional bounded classification and integration references |
| `targetRef`, `purpose` | What it grants access to and why; protected descriptive data |
| `validFrom`, `expiresAt` | Optional target validity; absent means unknown/not supplied, not unlimited assurance |
| `lastRotatedAt`, `rotationDueAt` | Optional recorded target rotation and next action, not password-change mandates |
| `reviewDueAt`, `lastReviewedAt/By` | Owner/access review schedule and recorded human review |
| `lastAccessAt`, `accessCount` | Derived from successful audited releases; not proof of target use |
| `rotationMethodRef`, `revocationMethodRef` | Protected instructions/references, never secret-bearing URLs |
| `consumerRefs`, `deployedVersionRefs` | Known users/deployments and observed injection versions; unknown consumers remain possible |
| `sourceRef`, `importedAt`, `sourceFormat` | Bundle/credential-store origin without secret values or personal paths |
| `custody` | Online or offline-recovery-only; governs retrieval, not merely a label |
| `deletedAt/By`, `purgeAfter` | Explicit deletion and retention, subject to backup limitations |

Do not impose periodic password changes solely because a password is old. Schedule
rotation for target requirements, compromise, departed access or explicit policy.
Use access reviews separately. Default review reminders can be 90 days, configurable;
expiration reminders 30/7/1 days, deduplicated and never secret-bearing.

Sensitive metadata (titles, usernames, targets, notes, consumer/recovery references)
is encrypted with the record. Minimum operational IDs, lifecycle/deadline fields and
audit decisions may remain queryable in the protected database; a recovery export
encrypts the whole snapshot. Unauthorized callers cannot enumerate record IDs or
metadata. Start with decrypt-on-authorized-list for the small household catalogue;
do not add a plaintext search index.

## Versions, access and external truth

`RecordVersion`: record/version ID, encrypted payload/metadata, encryption format,
key ID, wrapped data key, nonce/tag, actor, time, change reason and source.
Bind record/version/type to authenticated encryption. Preserve prior versions for
30 days initially, configurable by record class; compromised old versions are never
retrievable through normal APIs. Current ACL/state applies to every version.
Backup retention may outlive deletion; document the actual retention/purge bound.

`RecordGrant`: record ID, principal ID, operations (read/edit/manage-access), grantor,
created/expiry times, revision and revocation details. No transitive sharing in v1.
Only a current platform administrator or an explicitly authorized manage-access
holder may assign grants within policy; non-admin grants cannot create vault-wide
authority. Owners receive explicit grants; ownership itself is accountability.
Administrators may recover orphaned records, with audit. Creation is human-only in
v1; service/agent creation and grant management are denied by default.

Expired, not-yet-valid, retired or compromised records are denied for machine
retrieval; administrators may perform a step-up, reasoned recovery reveal with
audit. Deleted records require authorized restore first. Editing a record does
not rotate a credential at its target. Record a target rotation/revocation as
declared until a named backend check supplies timestamped verification evidence.
Never call a record deletion a revocation of the external credential.

## Certificates and key material

For parseable certificates derive subject, issuer, SANs, serial, SHA-256 fingerprint,
not-before/not-after, algorithm and key size, parse time and parser version. Store
derived provenance; distinguish parsed facts from operator-entered metadata. Never
infer trusted chain, deployment, renewal or revocation status just from parsing.
Link certificate, chain and private-key records via `relatedRecordIds`; each has its
own grants. Check key/certificate match only inside a protected backend operation.
Public certificates are trust material, private keys are secrets. Preserve exact
PEM bytes where recovery needs them. CA signing material remains off-cluster in
offline custody; see [portable recovery](portable-secrets.md).

## Agent grants and audit

`AgentApproval`: principal, owner, approving human, fresh-auth reference, operation
allowlist, target allowlist, audiences, numeric quotas, start/end timestamps, policy
revision, status and reason. Renewal creates a new approval history entry. Bind
tokens to the approval ID/revision; no agent refresh past its deadline. Quotas use
atomic transactions, including concurrent attempts. On suspension reject old grants
and outstanding tokens at the next enforced check.

`AuditEvent`: server time, event/request/run IDs, actor kind/ID, affected opaque ID,
operation, authorization decision, effective policy/approval revision, outcome,
safe reason code and correlation ID. No payload, title, username, bearer value,
request body or full URL. Protect audit access; retain 180 days initially, with
encrypted backups and documented limits. An administrator controlling the host can
tamper with local records; do not claim independent tamper-proof storage.
