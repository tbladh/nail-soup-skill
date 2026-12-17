# Platform operations

Operate from an authorized controller outside the cluster. Select the inventory,
Kubernetes context and recovery store explicitly before each change. Record site
roles, addresses, identities and service origins in operator-owned configuration.

Use [bootstrap](../bootstrap/README.md) for commands, [DNS and trust](lan-dns.md)
for access, and [installation verification](installation-verification.md) for checks.
Home Nexus observes the installation; it does not replace independent outage alerts.

## Recovery

For routine controller handoff use selected password-encrypted `.secrets.age`
exports following [portable secrets](../apps/home-access/docs/portable-secrets.md).
Restore only explicitly mapped files into private controller storage. Obtain current
inventory and pinned host keys independently, then prove access using the restored
identity without relying on ambient SSH-agent keys. Restoration works without the
vault; creating a fresh export requires a human administrator and verified HTTPS.

Record imports do not replace live credentials, OS credential-store entries or
workload delivery automatically. Verify consumer pickup before changing its source.
Keep offline CA custody and complete service-state backups independent. Account
leases and archive timestamps cannot revoke copied target credentials. Keep recovery copies until you have verified replacement coverage and restoration.

Back up the K3s datastore and matching server token together. Register selected
application data with the backup mechanism, retain a known-good version and test
restoration. Keep controller SSH, trust material and recovery access available
when Kubernetes, DNS or Home Access is unavailable. Secrets belong in protected
stores; paths and ownership references belong in site configuration.

Before networking or SSH changes, verify an independent recovery route. Before
destructive changes, obtain exact-target approval and verify recoverable backups.
Inspect and preview the owning playbook, apply one layer at a time, then verify
node readiness, DNS, storage persistence, authentication and service endpoints.
Keep outcomes and rollback instructions in the site's operational records.
