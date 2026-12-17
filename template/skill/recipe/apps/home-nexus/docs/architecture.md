# Architecture

Home Nexus is an implemented read-only operations application. Runtime Python
modules in `src/` use the standard library. Browser assets in `web/` use native
HTML/CSS/JavaScript. No Python web framework, SPA build system or package manager
is needed by the current application.

Responsibilities:

- `server.py`: bounded Kubernetes discovery, safe projections and HTTP transport.
- `freshness.py`, `worklist.py`: deterministic assessments and persistent task state.
- `review.py`, `review_prompt.txt`: retained evidence and a separate tool-free model
  interpretation; never infrastructure authority.
- `service_errors.py`, `observability.py`: classified log counts and failed-state
  aggregates, then sampled history lanes with explicit source coverage.
- `review_health.py`: deterministic publication/attempt freshness and failure
  projection, independent of model prose.
- Host/security/DNS observation scripts: fixed programmatic checks invoked by the
  owning platform services, separate from browser requests and model execution.
- `tools/build-content.py`, `catalog.py`: reviewed public-source packaging and
  curated explanations. Runtime observations and design explanations stay distinct.

Deployment is a dedicated OIDC proxy/nginx/Python pod. The Home Access OIDC proxy
is the sole Service entry point; nginx and Python listen on loopback. Nginx forwards
fixed routes to the API. Only Python receives the scoped reader token. ConfigMaps retain
flat runtime filenames even though source/tests/tools are separated in this project.
The host evidence services and private LGTM stack remain platform integrations.

Source-only changes preserve API routes, payload formats, resource names and public
trust. See [data/provenance](data-model.md), [integration](integration.md),
[threat boundaries](threat-model.md) and [operations](operations.md).
