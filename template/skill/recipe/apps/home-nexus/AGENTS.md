# Home Nexus

Root repository instructions apply. This is the existing cluster overview application,
maintained under the [shared application standard](../../docs/application-standard.md).

- Backend/collector modules live in `src/`, Python/Node tests in `tests/`, reusable
  build/check/live-verification tools in `tools/`, browser assets in `web/`;
  application RBAC/ConfigMap/relay manifests in `deploy/`.
- Platform entry points stay in `bootstrap/nexus*.yml`. Shared nginx/CA/Headlamp
  ingress resources belong to the platform; do not move or duplicate them casually.
- Nexus owns its nginx configuration, web ConfigMap, Service selector and dedicated
  Deployment. Never re-couple it to certificate downloads; its cohesive containers form
  one application, while CA is a separate lifecycle and readiness unit.
- Preserve live resource names, namespaces, API routes, payload formats and trust.
  Source-path changes do not authorize credential rotation or infrastructure redesign.
- Pages, assets and observation APIs require Home Access login. Keep the nginx and
  backend listeners on loopback behind the OIDC proxy; no anonymous reader bypass.
  Allow only the configured issuer and exact operator subject. Follow
  `docs/authentication.md`; preserve independent controller SSH/sudo access.
- Backend observations and deterministic rules establish health/worklist state.
  Agent prose is labelled interpretation and cannot verify completion or authorize
  infrastructure changes. The reviewer has no tool executor.
- Keep runtime membership discovered, stale/failed coverage explicit, remediation
  on its worklist view and health/hierarchy on the overview.
- `build-content.py` publishes an explicit reviewed source allowlist. Never include
  directory globs, protected state, keys, encrypted bundles or rendered credentials.
- Run `python tools/check.py` from this project after changes. It handles Linux/WSL
  backend tests, native Node tests and public content build. Live preview and smoke
  checks are separate and require a verified site/controller; see `docs/testing.md`.
- Use `../../docs/nexus.md` for deployment, scoped RBAC and live smoke checks. Keep
  independent controller recovery and the existing CA intact.
