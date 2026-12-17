# Home Nexus platform integration

Own platform-facing collectors, access and review schedules. Application runtime, manifests, tests and web assets remain under apps/home-nexus/. Use nexus-ui.yml for routine application reconciliation.

Follow [the owning runbook](../../docs/nexus.md) for prerequisites, inputs, retry
behaviour, verification and recovery. Commands run from the repository root; choose
the intended inventory explicitly. [Bootstrap index](../README.md).

## Maintained files

- [nexus-catalog.yml](nexus-catalog.yml): publish catalogue explanations and the
  selected Wikipedia platform source references without replacing deployed Nexus
  code or web assets. Uses the application's `tools/publish-catalog.py` and an
  optimistic resource-version test; concurrent changes fail rather than overwrite.
  Re-read and retry after coordination; verify live catalogue and discovery.
- [nexus-preview.yml](nexus-preview.yml)
- [nexus-review-bootstrap.py](nexus-review-bootstrap.py)
- [nexus-review-update.yml](nexus-review-update.yml)
- [nexus-review.yml](nexus-review.yml)
- [nexus-security.yml](nexus-security.yml)
- [nexus-sso.py](nexus-sso.py)
- [nexus-sso.yml](nexus-sso.yml)
- [nexus-ui.yml](nexus-ui.yml)
- [nexus.yml](nexus.yml)

## Site domains

The access policy's Nexus origin determines the application domain for rendered
Headlamp, Grafana and CA links and Grafana frame policy. Keep the conventional
service prefixes when using this rendering. Set `apps_domain` consistently in
inventory for host DNS observations and standalone DNS status. Verify links,
frames and DNS observations from the operator computer after changing the domain.
