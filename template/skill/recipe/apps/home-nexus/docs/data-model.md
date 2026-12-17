# Data and provenance

Runtime schemas are defined by the producers in `src/`; source is authoritative
for field names and format versions. Do not maintain a second handwritten schema.

- Snapshot: discovered nodes, workloads, Services/routes, volumes and metrics,
  projected to allowed fields with timestamps and source errors (`server.py`).
- Security/worklist: version and vulnerability evidence, stable component/location
  identities, deterministic candidates and verified closure (`freshness.py`,
  `worklist.py`). Controller/agent workflow notes are separate from observations.
- Retained review evidence: report IDs, bounded event/access/update projections,
  coverage and history. Review text binds to its exact report and carries model,
  timing and failure provenance (`review.py`).
- Public source catalogue: explicit file allowlist, hashes and source digest
  (`tools/build-content.py`). Hidden/site operations material is rejected even
  through a nonhidden directory alias.

Stale, missing, unassessed and failed sources remain explicit. Secret resource
metadata does not establish a secret's contents, safety, rotation or complete
revocation. Agent interpretation cannot establish health or task completion.
See the platform's [worklist contract](../../../docs/security-worklist.md) for
persistence/recovery and authoritative workflow boundaries.
