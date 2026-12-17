# Home Nexus

Read-only cluster overview and operational evidence application. Owner: cluster
operator. Implemented runtime; live status always comes from backend observations,
not this document. Follow [AGENTS.md](AGENTS.md) and the shared
[application standard](../../docs/application-standard.md).

Nexus requires Home Access login, with an explicit operator-subject allowlist.
See [authentication and recovery](docs/authentication.md).

## Structure

| Path | Responsibility |
| --- | --- |
| `src/` | Runtime API, assessments, workflow, collectors and reviewer prompt |
| `tests/` | Synthetic Python and Node tests |
| `tools/` | Local check runner, source packaging and explicit live verification |
| `web/` | Browser HTML, CSS, JavaScript and Nexus nginx configuration |
| `deploy/` | Application RBAC, ConfigMaps, dedicated workload, Service and deployment tasks |
| `docs/` | Architecture, data/provenance, integration, threat model, testing and operations |

## Local checks

From the repository root:

```bash
python apps/home-nexus/tools/check.py
```

Python 3 and Node.js are required; backend tests require Linux or WSL because the
reviewer uses `fcntl`. The Windows runner uses WSL for backend tests and native Node
for UI checks. No external Python/Node packages, site credentials or cluster access
are needed. See [testing](docs/testing.md) for scope and limitations.

## Project map

- [Architecture](docs/architecture.md)
- [Data and provenance](docs/data-model.md)
- [Integration contract](docs/integration.md)
- [Threat boundaries](docs/threat-model.md)
- [Testing](docs/testing.md)
- [Release and recovery](docs/operations.md)

Platform integration remains in `bootstrap/nexus*.yml`. Shared CA, ingress,
observability and controller recovery retain their platform owners. Preserve runtime
resource names, API routes and mounted filenames through source refactors. Local
history and site instructions belong in root `.operations/`, not this project.
