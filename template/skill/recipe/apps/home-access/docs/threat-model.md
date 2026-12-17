# Threat model and verification obligations

Local identity protections have native/API test coverage. Password login is sufficient
for administrator access. Optional passkey browser acceptance and production recovery
remain unverified; passkey acceptance does not gate password access. The human vault
has authorization, encryption, key-custody, audit-failure and recovery tests. Machine
secret delivery and agent operation grants remain design obligations.

## Human-vault target

The target is a private, already managed internal network, with authentication and
per-record authorization still required. Test hostile household identities, guessed
IDs, expired/stolen sessions, missing grants, stale edits, malicious input, stolen
SQLite/WAL, corrupted ciphertext, unavailable audit storage and lost wrapping keys.
Controls do not rely on being on the LAN. Human administrators and host/application
root remain trusted for decryption; this is not a zero-knowledge or root-resistant
vault. Audit storage in the same administrative domain is not tamper-proof.

Wrapping keys are separate from SQLite but remain in the protected service state,
so complete host/volume theft is a different threat from database-only theft.
Encrypted independent backups and controller recovery custody are required. The
same-USB isolated schema/key drill does not prove offsite or full-cluster recovery.
Offline JWT consumers may retain already-issued authority for their bounded token
lifetime (currently at most two minutes); their own cached sessions require their
documented validation boundary. Do not promise instantaneous global revocation.

Portable export is bulk secret release to a freshly authenticated human platform
administrator's controller. It commits audit before returning selected records over
verified TLS; age encryption and password custody occur locally. Export audit is
not proof that an archive was successfully saved. The client never uploads offline
payloads, and online import refuses them. Import approval tokens use framework
Data Protection, expire after five minutes, and bind archive/actor/current state.
Portable records carry no roles, grants, executable instructions or implicit restore
paths. A copied credential cannot be revoked by an archive timestamp; enforce its
scope/expiry at the target. Restore creates private files only, not live changes.
Password encryption does not prove sender identity, freshness or absence of revoked
credentials in an old snapshot. See [portable secrets](portable-secrets.md).

Assets: identity credentials and signing/session keys; vault payload and wrapping
keys; grants; controller recovery material; audit history. Trust boundaries: browser
to service, service to database/key store, workload to gateway, gateway to backend,
and production to independent recovery storage.

| Threat | Required control and proof |
| --- | --- |
| Household user reads another record or grants themselves admin | Server-side object/operation checks; cross-user and application-role isolation tests |
| Stolen agent key or prompt injection | Explicit targets/actions, atomic quotas, hard approval deadline, no authority-changing APIs; prove denial with old tokens |
| Compromised application invents platform claims | Trusted issuer/audience validation and local app roles; reject foreign/audience-mismatched tokens |
| Database or backup theft | Authenticated encrypted records, separately protected keys, password-encrypted complete recovery export; test wrong-key and tamper rejection |
| Root/service compromise | Minimize credentials and routes; cannot guarantee secrecy from a process that can decrypt; independently protect recovery/signing material |
| Logs or UI leak values | Redacted errors, no payload logging/tracing, no-cache reveal, output encoding, CSRF/CSP; synthetic canaries in telemetry tests |
| Replayed requests or concurrent edits | Fresh auth for sensitive actions, idempotency, revision checks and atomic quota tests |
| Audit/policy database unavailable or disk full | Deny privileged release/mutation; bound local spool; exercise failure and recovery |
| Old backup resurrects grants or credentials | Recovery mode invalidates sessions/agent approvals; reconcile revocations before reopening; rotate exposed external keys |
| Lost vault/SSO during cluster outage | Offline controller restore tooling, off-cluster encrypted recovery and independent operator access; isolated drill |
| Public example applies to wrong household | Explicit inventory/origin/identity inputs, no inherited bootstrap credentials; clean-room rehearsal |

Audit events in the same administrative domain are not tamper-proof. Record unknown
external outcomes and missing coverage explicitly. Never infer rotation from a
database update or credential safety from the absence of observed misuse.

Before production, test OIDC interoperability and adversarial authorization paths,
review dependency licences/advisories, and exercise recovery with synthetic secrets.
No real secret migration merely to validate the scaffold.
