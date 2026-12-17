# Credentials on the administration computer and cluster

## Two operator secrets

Open an unrecorded protected terminal for each choice. Explain where to save
the value independently of the cluster. Keep typed values hidden and never
capture generated values in logs, screenshots or chat.

1. Create the encrypted bootstrap bundle before writing media. In the first
   age prompt, type and confirm a passphrase or press Enter to generate one.
   The terminal immediately shows the generated value. Save it before entering
   it for verification. Reuse this bundle passphrase for subsequent recovery
   snapshots of this site. Track each archive's actual contents and coverage.
2. At Home Access bootstrap choose E to enter and confirm a distinct master
   password or G to generate and immediately display one. Save the generated
   password before pressing Enter. Escape cancels before the account changes.

Handle SSH, console, CA, service and backup secrets through tested protected
storage and independent recovery. Existing Wi-Fi credentials and store unlocks
may still be needed. Prepare the store adapter before dependent operations.
An unavailable adapter is a setup issue to resolve, never a reason to require
another human-managed machine password.

Select the credential path during preflight, before creating keys or configuring
backup. Discover the controller OS, whether it has an unlocked credential service,
and whether operations will run interactively or unattended. A Linux desktop, a
headless Linux server and WSL have different capabilities. Do not infer a usable
keyring from an installed Python package or a running D-Bus service.

## Separate custody from delivery

| Purpose | Custody and use | Required check |
| --- | --- | --- |
| Bootstrap SSH | Encrypted private key on the external controller; a dedicated SSH agent for the approved session | Pinned host identity, key authentication and elevation; retain an independent recovery route |
| CA signing | Encrypted CA key kept off the cluster; unlock in a protected terminal or the selected OS credential store | Existing authority retained on renewal; leaf names and chain verified; independent key/passphrase custody |
| Online shared records | Home Access vault, after identity, vault keys and recovery are operational | Explicit current grants, audited access, export and independent restore; storing a record does not deploy it |
| Portable handoff and recovery | Password-encrypted `.secrets.age` archives using the Home Access typed-record format | Decrypt on the receiving computer, validate cluster and selected records, then verify actual target access |
| Unattended service use | A narrowly delivered service credential, separate from the human unlock session | Successful service operation, restart/reboot, failure when credential is unavailable, backup and recovery |

Home Access cannot be the only source of credentials needed to start or recover
Home Access. Keep the minimum independent bootstrap material and encrypted exports.
Conversely, do not introduce a second independently edited password database just
to support Linux. Once the vault is operational, distinguish its current record
from an offline recovery snapshot and a service's delivered copy. Reconcile them
explicitly; never silently substitute a stale copy after a denied lookup.

## Manage the bootstrap SSH key

Explain which host account the key controls, where the encrypted private key and
its unlock credential will live, who can use them and how access can be recovered.
Use the site's recorded identity and authorized session when available. Check the
public fingerprint before reuse. Preserve existing keys and store entries on retry.

For a new identity, prepare a site-specific path with owner-only access. Generate
an Ed25519 pair and a cryptographically random passphrase inside a protected
controller process. Store the passphrase under a unique site, purpose and key
reference in the approved credential store. Use the controller helper's
`bootstrap-ssh` entry for the site and reserve `automation-ssh` for the
separately approved automation account. Verify storage and retrieval before
relying on the new key.

Use a private process channel to unlock the key in a dedicated SSH agent for the
approved session. Keep secret values out of chat, logs, command arguments,
environment variables, clipboard and temporary files. Verify a signing operation
with the matching public key from the environment that will run enrollment.
Pass `--public-key` to the installer and the corresponding `--identity` to
the fleet probe. Verify pinned host access after boot. End the session's key
access when work finishes. [OpenSSH agent operations](https://man.openbsd.org/ssh-add)

If custody or loading fails, diagnose and repair the integration before retrying.
Explain any required store unlock or existing-key prompt and open the protected
input yourself. Never ask the operator to invent, copy or remember a generated
key passphrase. If secure management is unavailable, state the precise blocker
and continue independent work.

Record only the purpose, owner, authorized users, public fingerprint, storage
references and recovery procedure. Facilitate an independent encrypted recovery
copy and verify restored access without the original agent or store. For rotation,
verify the replacement before revoking the old public key on the hosts and
checking denial. Preserve an independent administration route throughout.

## Choose a supported controller path

The recipe's `bootstrap/controller/controller_secrets.py` implements macOS
Keychain, Windows Credential Manager including WSL, and Linux Secret Service.
Use the [tracked site identity](../recipe/bootstrap/controller/README.md#cluster-identity)
for all adapters and external credential paths. Check prerequisites before
calling the helper. Do not proceed until a selected path can retrieve the credential
for its real consumer without exposing its value.

On native Linux, use explicit protected-terminal entry for interactive bootstrap
operations, encrypted SSH keys and a dedicated agent. A desktop Secret Service is
an option only with a working, unlocked session and a tested adapter. Headless
installations must not assume a desktop session, login keyring, display server or
automatic unlock. If the required adapter is absent, prepare and test the scoped
integration in the operator repository, or use an available supported controller.
Explain the concrete prerequisite and continue independent setup work; a missing
adapter is not a reason to abandon the operator's installation.

For agent-led CA creation, use managed generation and verify site isolation.
For recovery of an existing manually protected CA, use the protected-terminal
workflow in [the certificate runbook](../recipe/bootstrap/web/README.md), with
`--interactive-ca`. A new installation uses `--create-ca`; renewal retains
the existing authority. This supplies CA operations without implying that the
general OS-store helper or every backup consumer supports native Linux.

Prefer the existing portable secrets contract for recoverable records over another
ad hoc JSON password file or proprietary encrypted bundle. Creating bootstrap
records and importing/exporting online records must preserve record identity,
purpose, cluster association and unlocking dependencies. Keep CA signing custody
outside routine agent exports. Existing recovery archives must remain usable until
their replacements have passed independent recovery checks.

Before each protected terminal sequence, explain which password is requested and
why. Preview confirmation and verification prompts. Archive
encryption does not make these passwords interchangeable. Do not ask for a secret
in chat, put it in argv/environment, or retain it in transcripts.

## Move from bootstrap custody to vault handoff

After identity, vault keys and matching recovery are verified, identify the
bootstrap records that belong in the shared vault. Use typed records and preserve
key-unlocking dependencies. Preview and verify the import without exposing values;
keep CA signing material in offline custody. Recording a secret in the vault does
not replace its target credential or prove that a service has picked it up.

Use the maintained [portable export and restore workflow](../recipe/apps/home-access/docs/portable-secrets.md)
for the receiving controller. Select only the required records, retain a separately
password-encrypted archive, and verify restored access without the original OS
store, SSH agent or running vault. Keep the operator repository/Git bundle and
ordinary inventory separate from the secrets archive; include only the minimum
supporting trust material needed to validate access. A provisional platform-specific
export is not a reason to maintain a competing secret-record format after the
standard vault workflow is available. Preserve independent bootstrap recovery
until the replacement route has been verified.

## Provision Linux unattended service credentials

Where the target supports it, `systemd-creds` plus `LoadCredentialEncrypted=` can
deliver a credential to a systemd service. Select the key mode explicitly and test
the actual host; do not silently downgrade from a TPM-bound mode. A host-key-only
credential is decryptable with that host's key. If the key and ciphertext are both
on an unencrypted disk, this does not protect against possession of that disk or
root on the running host. See [systemd credentials](https://systemd.io/CREDENTIALS/)
and [key modes](https://www.freedesktop.org/software/systemd/man/latest/systemd-creds.html).

Keep the recoverable credential in an independently password-encrypted archive,
with its archive password held separately. After replacing the OS or losing a TPM,
recover from that archive and provision a new service credential; a host-bound
encrypted blob alone is not a portable backup. Identify the physical failure
domain: a second virtual disk on the same computer tests VM recovery, not recovery
from loss of the computer.

Encrypted service credentials require a complete consumer integration. The
packaged backup workflows include K3s snapshots, Home Access, telemetry backups,
pre-upgrade snapshots and recovery verification. Some existing paths expect a
root-only password file. Do not replace only that file with ciphertext or change
one service while leaving other consumers disconnected. Discover every selected
consumer, wire its service execution context and verify it before adopting another
credential mode. Preserve an existing installation's working mode during changes;
do not delete its credential or rotate its repository password as a side effect.

Acceptance for a new adapter includes:

1. No secret values in Git, command arguments, logs or retained plaintext password
   files. Store/archive unlock passwords never enter environment variables. Confine
   runtime delivery to the intended service; prefer a protected credential file or
   descriptor and document any application-required environment exposure.
2. The real unattended job succeeds without an interactive SSH agent or desktop
   keyring, including after a service restart and host reboot.
3. Missing, damaged or wrongly bound credentials fail closed without a plaintext
   fallback. Interrupted provisioning can be retried without losing the old route.
4. A backup is created and restored with integrity and matching-key/token checks.
   A scratch restore is identified as such; it does not prove a replacement boots.
5. A separately retained archive is unlocked on a fresh controller and can rebuild
   the service credential without the running vault or the old host key. Verify
   restored administration against independently retained pinned trust.
6. Every selected backup consumer uses the intended credential version. A vault
   update is not rotation until consumers and targets have been verified.
