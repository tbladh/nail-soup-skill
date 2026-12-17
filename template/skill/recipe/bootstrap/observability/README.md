# Shared observability

Own LGTM collectors, access, retention, delivery acceptance and encrypted snapshots. Application instrumentation and dashboards belong to the application repository.

For Home Access sign-in, explicit human role admission, credential pickup,
revocation checks and independent native recovery, follow
[Grafana SSO](grafana-sso.md). Ingress publication alone does not configure SSO.

Controller credential preparation defaults to this checkout's
`.local/observability/credentials.json`, regardless of its directory name or the
shell's current directory. `observability-secrets.py --path PATH` and the playbook's
`observability_controller_credentials` variable select another protected location.
Keep the producer and consumer on the same path; existing values are preserved.

Follow [the owning runbook](../../docs/observability.md) for prerequisites, inputs, retry
behaviour, verification and recovery. Commands run from the repository root; choose
the intended inventory explicitly. [Bootstrap index](../README.md).

## Maintained files

- [application-targets.yml](application-targets.yml): validate and reconcile the
  canonical collector configuration from registered application Services without
  redeploying LGTM, packages or unrelated hosts. A missing target fails before
  configuration replacement; repeat after correction. The template is validated
  before install and the prior root-only file is retained for rollback. Verify
  scrape `up` and signal arrival separately.
- [alloy.config.j2](alloy.config.j2)
- [grafana-bootstrap.py](grafana-bootstrap.py)
- [grafana-ingress.py](grafana-ingress.py)
- [grafana-publish-tasks.yml](grafana-publish-tasks.yml)
- [grafana-publish.yml](grafana-publish.yml)
- [observability-access.py](observability-access.py)
- [observability-access.yml](observability-access.yml)
- [observability-backup.py](observability-backup.py)
- [observability-backup.yml](observability-backup.yml)
- [observability-build.py](observability-build.py)
- [observability-secrets.py](observability-secrets.py)
- [observability-verify.py](observability-verify.py)
- [observability-verify.yml](observability-verify.yml)
- [observability.yml](observability.yml)
- [telemetry-relay.py](telemetry-relay.py)

- [alloy-update.yml](alloy-update.yml) updates installed host collectors serially,
  preserving configuration/WAL and verifying service/evidence recovery. Shared
  checksum-pinned installation tasks live in [alloy-package-tasks.yml](alloy-package-tasks.yml).
- [component-update.yml](component-update.yml) takes `observability_component` and
  redeploys only that installed service from the canonical resource builder, with
  preview and readiness checks. See [the operating procedure](../../docs/observability.md#independent-pinned-collector-and-service-updates)
  for inputs, verification, retry and rollback.

## Restricted Grafana browser access for a new site

Deliver access from the operator's actual computer when monitoring is selected.
The backend-only port is not a browser handoff. Native sign-in can provide limited
operator access independently of a separately verified SSO integration. This
renderer does not configure SSO. When Home Access SSO is a selected outcome, native
access is staging/recovery access and does not complete that outcome. Verify the
client registration, role policy, protocol trust and actual consumer session
separately; retain current provisioner/backup authentication until replacement
credential pickup has been verified.

Select the HTTPS origin and exact operator source networks from the verified site.
First establish DNS/TLS and source preservation (`externalTrafficPolicy: Local`
where required), working Grafana credentials, a recoverable database and data-source
configuration. Changing `GF_SECURITY_ADMIN_PASSWORD` does not reset a password in
an already initialized database; verify the selected account first. Never publish
an unknown/default login or enable anonymous access to avoid credential setup.

`observability-build.py` accepts `--grafana-origin` and `--frame-origins` (JSON array)
for the Grafana root URL and allowed embedding origins. Full and Grafana-only renders require a site
HTTPS origin. The SSO policy supplies both values when selected. Explicit values
must agree with that policy. Without a policy or frame list, only same-origin
framing is allowed. Set the exact Nexus origin to embed panels. Render a component-only Grafana
release to avoid changing other independent services. The same inputs must be
retained in the owning deployment configuration; CLI output alone is not ownership.

`grafana-ingress.py --origin HTTPS_ORIGIN --operator-network EXACT_CIDR` renders
only a restricted Grafana ingress and its source allowlist. Repeat the network
argument for each approved operator source. Inspect it, use a server dry run and
apply with the owning access field manager after credentials/trust checks. It does
not publish Loki, Mimir or Tempo, mutate credentials, configure SSO or relax backend
network policies. For example, from a verified operator repository:

```sh
python3 bootstrap/observability/grafana-ingress.py --origin https://grafana.apps.example.test --operator-network 192.0.2.4/32 > .local/grafana-ingress.json
kubectl apply --server-side --field-manager=nail-soup-observability-access --dry-run=server -f .local/grafana-ingress.json
kubectl apply --server-side --field-manager=nail-soup-observability-access -f .local/grafana-ingress.json
```

Replace example values with the selected installation. Verify the trusted HTTPS
login and a real telemetry query from the operator's computer, then denial from
unapproved sources including forged forwarding headers. Keep secure cookies and
sign-in enabled; configured embedding does not authorize another origin to read
telemetry. Add the working link/access mode to Nexus and verify discovery. Readiness
requires actual signal arrival, not just configured dashboards or a healthy pod.

A tunnel is an alternative only when its complete client path is tested. An HTTP
backend port-forward may fail secure-cookie/login/origin requirements and must not
be advertised as a working workaround without testing. Preserve HTTPS and scope
all listeners to loopback. Keep the independent management route when changing
access. Retry with the same reviewed inputs; no deletion/rotation occurs. Roll back
the owned ingress/middleware to the previous snapshot, preserving stored data and
credentials. Re-check native account access after changes and restarts.

## Grafana publication inputs

Both the full monitoring playbook and Grafana-only publication call
`grafana-publish-tasks.yml`. Set `grafana_origin` to the selected HTTPS origin and
`grafana_operator_networks` to the approved source CIDRs in site inventory.
Use the same origin in the Grafana SSO policy. The procedure renders the route
and middleware together, previews them, and applies them under the access field
manager. Keep source preservation and test access from approved and excluded
clients after initial publication and subsequent reconciliation.

For an existing installation, preview field ownership before applying. If a
previous owner conflicts, reconcile that owner's configuration deliberately.
Do not force ownership or broaden the source list to bypass a conflict.

## Windows credential custody

The access helper uses the shared `bootstrap/controller/service_access.py` module.
Select one credential, site, HTTPS origin and account per operation. The site and
origin identify its Windows Credential Manager entry. Import refuses replacement
unless `--replace` is supplied.

Run from the operator repository in Windows Python. For example, replace the site,
origin, account and protected WSL file path below with the selected installation.

```powershell
python bootstrap/observability/observability-access.py --site birch --origin https://grafana.apps.birch.test --account operator --credential grafana --install-from-controller --controller-credentials /protected/service-credentials.json
python bootstrap/observability/observability-access.py --site birch --origin https://grafana.apps.birch.test --account operator --credential grafana --verify --ca-file C:/protected/site-root-ca.crt
```

Verification uses trusted HTTPS and refuses redirects. It checks Grafana account
identity, Open WebUI sign-in, or an authenticated coding model catalogue. It does
not generate inference requests. Gateway administration uses manual reveal because
this helper does not implement its browser session protocol. Use `--show` to open a
masked local dialog with deliberate reveal and automatic closure after one minute.
Never collect screenshots or record this dialog. Secrets are not written to stdout,
the clipboard or error messages. System TLS trust may be used instead of `--ca-file`.
Importing an entry associates it with the supplied origin; verify that origin first.
