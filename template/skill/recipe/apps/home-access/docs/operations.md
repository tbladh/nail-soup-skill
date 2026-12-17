# Operations, release and recovery

General SSO deployment is not qualified. Human identity and the vault are
implemented and explicitly enabled; release qualification is separate from runtime
activation. The restricted enrollment and controlled integration-test procedure is
in [deployment](deployment.md); local commands are in
[identity development](identity-development.md). Human vault enablement requires
matching keys and verified recovery. Autonomous agent operations remain separate;
general SSO release retains its qualification gates. Site status and receipts live
in `.operations/`.

## Release ownership

This application owns its build, dependency lock, migrations, tests and future
deployment manifests. The platform owns shared ingress/TLS, observability delivery
and backup integration. Pin immutable images, run non-root with minimal filesystem
writes, restrict database/key files, do not mount host admin sockets or kubeconfigs.
Do not expose a developer launch profile to the LAN. Probe liveness separately from
readiness: key/database/authorization failures must never report ready.

Keep separate persistent identity signing keys, data-protection keys and vault
wrapping keys. Record key IDs and rotation dependencies. Persist SQLite on supported
local storage; use SQLite online backup, not an arbitrary live file copy. Set
resource/storage limits after measuring and monitor database, audit, backup and key
availability. Emit redacted structured logs, metrics and traces to the existing
stack; verify actual arrival and backup receipts.

## Backup and encryption

Payload encryption protects records in the live database; it does not encrypt every
SQLite page or all identity/audit metadata. A copied `.db` plus a password is not
automatically an encrypted database. Produce a consistent complete recovery package
and encrypt it with a maintained tool such as the existing age passphrase flow.
If full live database encryption becomes a requirement, evaluate a maintained SQLite
encryption distribution and its licensing separately; do not invent page encryption.

The online service needs unattended access to its operational keys. A password-only
unlock at every restart conflicts with automatic recovery; specify key custody and
unlock behaviour explicitly. The off-cluster recovery package may be passphrase
protected and manually unlocked. Never persist its passphrase beside it or request
it in chat. Back up the database, schema/build manifest, required keys, audit spool
and custody references together; recovery-only CA material stays off-cluster.

Backups use encrypted USB storage initially, but the only recovery copy must not be
on the cluster's own disk. The same USB is not offsite resilience. Document retention,
restore points and what secret versions remain recoverable after deletion.

## Restore and rollback qualification

1. Obtain the independent recovery package and compatible release on an authorized
   controller. Ask for location and explain the terminal passphrase prompt first.
2. Decrypt only into protected storage, validate format/integrity and restore to an
   isolated instance; validate database and key compatibility without printing values.
3. Enter recovery mode: invalidate sessions and agent approvals, disable automated
   consumers and require a verified human before reopening. An older backup is not
   current revocation truth. Reconcile or rotate external credentials as needed.
4. Verify operator authentication, one synthetic vault reveal, metadata/ACL isolation,
   audit writes, existing trust and controller access. Re-enroll authenticators if needed.
5. Re-enable consumers individually, verify telemetry/backup, record evidence and
   remove protected temporary plaintext. Preserve previous known-good encrypted copies.

Migrations require pre-change consistent backups and declared compatibility. Image
rollback alone cannot undo a schema/key change. Test restore before retiring old
keys or the existing bundle. See [portable recovery](portable-secrets.md).

On real deployment, maintain the Nexus service link, topology, technology explanation,
health discovery and recovery references. An undeployed planning project gets no
healthy service entry.
