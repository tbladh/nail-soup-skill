# Security maintenance

Keep version freshness distinct from vulnerability evidence. Record source links,
timestamps, assessed identities and unknown or stale coverage. Agent interpretation
does not authorize infrastructure changes or verify that a finding is resolved.

Select the inventory and current context. Confirm an independent recovery route and
tested snapshots before host, networking or cluster updates. Use the owning playbooks
for host security packages, K3s, ingress and storage controllers. Preserve existing
resource identities, claims, trust and rollback artifacts. Update one layer at a time.

Preview intended versions and targets, apply serialized changes, then check node
readiness, application availability, authentication and fresh backend evidence.
Reboot only in an authorized maintenance window. For routing changes, hold an
independent pinned management session and arrange timed rollback.

Use the [security worklist](security-worklist.md) for observations and backend closure
criteria. Keep actual findings, change history and recovery receipts in site-owned
records. A newer release alone is neither a vulnerability finding nor proof of safety.
