# Portable secrets and controller handoff

Export is the normal workflow. Select records in **Vault → Export for controller
handoff** and run the prepared command from this application's directory on the
receiving computer. Use Python 3 and the reviewed `age` CLI. Run
`python tools/setup-age.py` to install the checksum-pinned official binary locally
without changing system age or requiring elevation. The runtime server does
not need age or receive the archive password. Linux/WSL is required for restoration
to owner-only files; export/inspection also work on Windows with age available.

```bash
python tools/vault-transfer.py export \
  --origin https://auth.example.test --ca /protected/trusted-ca.pem \
  --cluster example-household --ids RECORD_UUID,UNLOCK_RECORD_UUID \
  --output /protected/handoff.secrets.age
```

Obtain the private CA independently; omit `--ca` only when system trust already
validates the origin. TLS verification cannot be disabled, redirects are not
followed and proxy environment variables are not used. Only a fresh, enabled,
unlocked human platform administrator can export/import. Password login suffices.
Readers/editors and agents cannot bulk-export. Only explicit selected current,
non-deleted records are released; include key-unlocking dependencies. Records with
an assigned cluster must match the explicitly requested cluster. An unassigned
record's cluster association is operator-declared, not independently verified.

For online export, sign in with the Home Access username and login password.
In the private age terminal, enter and confirm the archive passphrase or press
Enter to generate and display one immediately. Save the generated value before
entering it to verify encryption. The installer can create its initial console
archive offline before Home Access enrollment using the same age prompts.
These are different credential purposes; the archive password can be independent.
Login cookies remain in memory and logout is attempted before encryption prompts.
No password is passed in arguments/environment or written into the archive. Keep
the archive password independently of the archive and the vault it may recover.
Choose a strong archive passphrase; password encryption cannot make a weak one safe.

Records pass over authenticated HTTPS to controller memory. age reads the archive
password from the terminal and encrypts locally. No plaintext temporary JSON file
is created. The verified encrypted file is published without replacing an existing
destination; choose a protected directory and a new filename. Interrupted exports
leave existing files untouched. An export audit records release to the controller,
including archive/selected-record IDs, not proof that encryption or target
administration subsequently succeeded.

## Inspect and restore without the service

```bash
python tools/vault-transfer.py inspect --archive /protected/handoff.secrets.age
python tools/vault-transfer.py restore --archive /protected/handoff.secrets.age \
  --cluster example-household --mapping /protected/restore-map.json \
  --directory /protected/new-controller
```

Inspection shows IDs, types, revisions, cluster and timestamps, never values.
`restore-map.json` is an explicit object such as
`{"RECORD_UUID":"ssh/automation","UNLOCK_RECORD_UUID":"passwords/automation"}`.
Paths come from this operator-selected mapping, not executable instructions in an
archive. Restore requires a new directory, creates directories as 0700 and files as
0600, verifies owner-only directory enforcement, preserves exact bytes, and never
overwrites existing state. Use Linux controller storage under WSL; permissive
mounted Windows drives and group/world-writable parents are refused. An I/O failure
can leave a private partial restore directory; review it and choose a new directory
for retry. No network calls, shell commands, role assignment, OS credential-store
updates or Kubernetes deployment occur during restore.

For SSH handoff, restore the selected private key and its unlocking credential.
Load the key into a dedicated controller SSH agent using the recovered credential
through a protected terminal/credential helper. Obtain inventory and pinned host
keys from the independently trusted configuration source. Resolve the intended
host, require strict host-key checking and its enrolled alias, and perform a
read-only hostname/cluster-health check before administrative changes. Do not copy
CA signing keys into a routine agent handoff. The archive is not authorization to
change a cluster; the operator still designates the target and permitted scope.

Copied credentials retain the authority enforced by their targets. A timestamp in
this file cannot expire a copied SSH key or retract a disclosed password. Use
target-scoped credentials, revoke/rotate at the target when handoff ends, and verify
consumer pickup before retiring a prior credential. Old encrypted exports remain
sensitive after a newer export is made. Encryption authenticates ciphertext, not
the sender's identity or freshness: establish provenance/currentness independently.

## Typed records and file contract

The file is binary age passphrase ciphertext, ending in `.secrets.age`. Decrypted
content is a bounded UTF-8 JSON object; no ZIP/tar extraction is involved. age's
published format owns encryption and password derivation. The tool accepts only
passphrase mode, with a bounded scrypt work factor; larger future work factors
require a reviewed tool update. [age documentation](https://github.com/FiloSottile/age)

Required top-level fields:

| Field | Contract |
| --- | --- |
| `format`, `schema` | `home-access-secrets`, integer `1` |
| `archiveId`, `sourceVaultId` | Canonical UUIDs; vault identity persists in its DB |
| `createdAt` | UTC/offset timestamp, a snapshot declaration, not freshness proof |
| `profile` | `handoff` or `transfer`; neither claims full service disaster recovery |
| `clusterId` | Explicit operator-selected cluster identifier |
| `records` | 1–128 records with `id`, positive `revision` and typed `payload` |
| `offlineRecords` | Optional offline payloads matching catalogue reference IDs |

Maximum decrypted document is 2 MiB; encrypted input is at most 4 MiB. Metadata and
payload are inside encryption. A payload has `kind`, `title`, `username`, `password`,
`note`, `url`, optional `material`, `context` and `custodyReference`. Common fields
support existing records; validation rejects values incompatible with their kind.

| Kind | Required contents |
| --- | --- |
| `credential` | Login password, optional username/HTTP(S) website and notes |
| `token` | Opaque secret value and optional notes; no username/website |
| `secure-note` | Human-readable note; no recoverable password fields |
| `key-material`, `secret-file` | Exact bytes as canonical base64, safe basename, format and optional unlocking-record UUID; 1–65536 bytes |
| `offline-reference` | Custody reference only; no key/file/password/note payload |

Material format is one of `raw`, `utf8`, `pem`, `openssh`, `der`, `json`. It is a
declared format, not a certificate-validity or key-authentication claim. `context`
contains cluster ID and purpose. No arbitrary commands, roles, claims or restore
paths are accepted. Unknown types/fields/schema versions and duplicate JSON members
are rejected, never silently dropped. Binary and non-UTF-8 data round trip exactly.

## Import selected records

```bash
python tools/vault-transfer.py import --origin https://auth.example.test \
  --ca /protected/trusted-ca.pem --archive /protected/selected.secrets.age
# Repeat with --apply to approve the previewed import in the terminal.
```

The client always removes `offlineRecords` before online preview/apply. The server
also rejects nonempty offline payload collections. Routine exports contain only
references to offline holdings. To assemble a complete secrets handoff locally,
`assemble --archive CURRENT --supplement OFFLINE_ARCHIVE --output NEW.secrets.age`
adds matching offline holdings from another encrypted archive of the same cluster.
Unknown, missing or conflicting custody identities must be reconciled explicitly.
`restore --include-offline` is an explicit additional permission to restore those
payloads through the same selected mapping; it never installs them onto a cluster.

Preview returns counts and a five-minute, Data-Protection-encrypted approval token
bound to the archive, actor, destination and current revisions. Apply rechecks the
preview and current authorization, then commits encrypted records, mapping receipts
and audit atomically. Destination ownership is the importing human administrator;
foreign grants, users and roles are not imported. Repeated unchanged imports are
no-ops. Updates require `--allow-updates`, increasing source revision and unchanged
local state. Local edits/deletion/grant changes and stale previews cause conflicts.
Import never rotates external credentials or performs target operations.

## Recovery boundary and qualification

This format replaces portable secret transport, not a complete identity-service
backup. Record exports omit identity users/password verifiers, grants, audit history,
old/deleted versions and service signing/session/wrapping keys. Continue the
quiesced encrypted service backup and matching-key restore procedure. Keep a verified independent recovery copy.

Synthetic checks cover typed vault/file round trips, binary bytes, dependency
mapping, idempotency/conflicts, audit failure, role/fresh-auth/CSRF denial, real age
encryption/decryption/tamper rejection and offline private-file restore. They do not
qualify real bundle migration, live target handoff, clean hardware bootstrap or
full cluster disaster recovery. Preserve an independent recovery route.
