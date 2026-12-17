# Human vault and key custody

Open **Vault** to add passwords/tokens or secure notes, search accessible titles and
usernames, edit an item, reveal/copy it, share read/edit access, or move it to deleted
items and restore it. Owners and platform administrators manage sharing/lifecycle.
Editors can read and edit; readers cannot change records. Platform administrators
can access all records. This is shared storage, not a zero-knowledge personal vault.
Agent/service retrieval is not enabled.

## Share and inspect access

As an item owner or human platform administrator, choose **Vault → Open** on the
item and find **Share this item**. Choose the recipient from the account dropdown, select
**Can read** or **Can read and edit**, then choose **Save access**. Sign in again if
the service requests fresh authentication. The recipient must be an existing active,
unlocked human account; create it through Administration first if necessary.
Owners and human administrators do not need an explicit grant. Accounts with an
existing grant remain selectable for removal even if disabled, expired or locked;
the dropdown does not make them eligible for a new grant.

The same section lists explicit username/permission grants. Select **Remove explicit
access** and save to remove such a grant. Read permission includes reveal/copy;
edit permission also allows content changes, but does not permit sharing or deletion.
These are vault permissions: read access to an administrator credential can still
confer administrator authority at its target.
Owners and platform administrators retain implicit management access. A record grant
cannot remove that access, and promoting someone to administrator is unnecessary for
sharing an item. Disabling an account, lockout and account lease expiry still apply.

The current UI has no consolidated per-user/per-record access report and the grant
list does not enumerate implicit owners/administrators or explain all effective
account-state restrictions. Check explicit grants per item; do not interpret an empty
list as meaning nobody else can read it. Agent/service vault access remains denied.
Removing a grant cannot retract a previously copied credential at its target.

Reveal, copy, editing, sharing and lifecycle changes require a sign-in within five
minutes. Password authentication suffices. Reveals commit a durable audit before
returning plaintext. Lists omit passwords and notes. Titles, usernames, website
addresses, passwords and notes are encrypted before SQLite writes, including WAL.
Search filters the caller's authorized catalogue; there is no plaintext index.

Each version uses a random AES-256-GCM data key and nonce, with record/version/key
identity authenticated as associated data. A dedicated RSA-3072 key wraps data keys
using OAEP-SHA256. Framework cryptographic implementations are used. The wrapping
key is under private state in `vault-keys`, separate from SQLite, Identity signing
keys and session protection. Owner-only custody and an encrypted independent
recovery copy are essential. Database theft lacks the wrapping key; host/application
compromise can still expose authorized plaintext.

## Installation and upgrades

`HomeAccess:VaultEnabled` defaults to false. On a new installation, explicit
`--operation initialize` with that setting enabled creates the schema and wrapping
key. Bootstrap the exact human operator, then verify encrypted backup/restore before
use. On an existing installation, stop writes and take a verified pre-upgrade backup,
run the new image's `--operation initialize-vault` against existing protected state,
verify a new encrypted backup, and only then enable the vault. This is a schema
upgrade; do not use the former image-only procedure unchanged.

Missing keys with existing records cause failure, never automatic replacement.
`verify-state` checks the canary and every retained version's decryptability.
The platform's quiesced encrypted snapshot includes database and private key
directory together. Keep the matching version and keys available off-cluster.
The same-device restore drill is not full disaster-recovery or offsite qualification.
Never put the only access-service recovery key inside its own vault.

## UI and operational limits

Passwords are generated using browser Web Crypto, with 24 random characters by
default and a 16–64 range. Generated values are not saved until submitted. Show/hide
controls preserve paste and autofill; revealed detail is cleared on close/tab hide.
Clipboard contents are not guaranteed private or erased from clipboard history.

Saving a different value does not rotate a credential at its target. Deleting an
item does not revoke external access. Deleted items and encrypted prior versions
are retained; permanent purge and historical-version reveal are not offered.
Selected human-administrator exports and occasional imports use the
[portable secrets contract](portable-secrets.md). Key material and secret files
preserve bounded exact bytes, with distinct forms; offline references hold no
payload. File downloads are plaintext and must be protected on the receiving device.
Automatic key rotation and workload-secret delivery are not implemented. Legacy
conversion is explicit controller tooling; no real bundle is migrated automatically.
CA signing material remains offline. Portable records do not replace the complete
identity-service snapshot and its independently held keys.

UI decisions follow [NIST password usability guidance](https://pages.nist.gov/800-63-4/sp800-63b.html)
and the [WAI-ARIA dialog pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/):
labelled controls, visible keyboard focus, password-manager compatibility, native
modal dialogs and explicit destructive-action confirmation.
