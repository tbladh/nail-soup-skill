# Threat boundaries

Assets: projected operational data, scoped reader token, workflow/history storage,
private host evidence and retained reviews. Browser-supplied values and observed
text are untrusted; escape them, constrain URLs and never execute model output.

The API token is mounted only in Python. Its RBAC excludes Secrets, arbitrary
ConfigMaps, pod logs/exec and resource writes. The browser has no backend command
capability. Host observer privileges are separately scoped and must not be inferred
from the UI's read-only policy.

Public source packaging is an explicit reviewed allowlist, with hidden-path,
repository-escape, symlink-alias and private-key checks. These are defence layers,
not an excuse to add unreviewed sources. Local tests demonstrate exclusion of
`.operations/`, `.local/` and hidden aliases without reading real site data.

Review prompts treat observations as untrusted text. The model has no tool executor;
format validation does not establish factual accuracy. Missing coverage remains
visible. control-plane host, ingress or network failure can make this UI unavailable; it cannot
serve as its own independent outage alert or replace tested backups.
