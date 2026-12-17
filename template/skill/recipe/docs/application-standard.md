# Repository-owned application standard

Root `AGENTS.md` is the instruction entry point. Each application adds only its own
constraints in `apps/<name>/AGENTS.md` and links this shared standard.

## Structure and ownership

| Path | Purpose |
| --- | --- |
| `README.md` | Purpose, implemented status, prerequisites, local check command and project map |
| `AGENTS.md` | App-specific boundaries and required verification |
| `src/` | Runtime code and runtime-owned resources, using language-native project conventions |
| `tests/` | Synthetic automated tests, separate from runtime payloads |
| `tools/check.py` | Credential-free local build/test entry point, callable from any working directory |
| `tools/` | Reusable development/build/live-verification tools; live access must be explicit |
| `docs/` | Architecture, data/provenance, integration, threat boundaries, testing and operations |
| `deploy/` | Application-owned deployable resources, only when implemented |

Do not add empty deployment projects or pretend a scaffold is production-ready.
Language-specific solution files, lockfiles, assets (`web/`) and active delivery plans
belong beside these boundaries when useful. Completed plans, dated check receipts,
one-off scripts and site particulars belong in ignored `.operations/`. Runtime and
controller state belongs in ignored `.local/`; neither is application source.

## Architecture and integration

Prefer one coherent service with explicit internal responsibilities over speculative
frameworks or distributed layers. Distinguish observation, policy and persistence
from transport/UI. Use deterministic enforcement for security and lifecycle rules;
agent interpretation never establishes authorization or verified health. Documents
must distinguish implemented behaviour from planned capabilities.

Each service owns its readiness, liveness, configuration, release and recovery unit.
Cohesive sidecars may share a pod; unrelated services may not. Platform entry points
can orchestrate application-owned resources without duplicating ownership. Local
build/test commands never require live credentials, read recovery bundles or mutate
the cluster. Keep stable runtime contracts through source-only refactors.

Use standard protocols where applicable, explicit configuration inputs, redacted
structured observability and the platform's deployment/telemetry contracts. State
the authentication boundary: public projected observations are different from
private identity/vault operations. Do not copy one application's exposure policy
into another merely to make them look alike.

## Verification and release

Both first-party account menus use the same initials avatar, native disclosure,
profile layout and CSS account-menu contract. Keep that small style block identical
in each app so deployment remains independent. Profile fields come from the current
authenticated identity, never inventory or hard-coded operator names. Do not fetch
third-party avatar images. Logout must use the owning session handler and retain
CSRF protection for identity writes. Nexus clears its own session before directing
the user to Home Access's explicit sign-out confirmation. This is not a universal
logout/revocation mechanism for every relying application.

From the repository root, run `python apps/<name>/tools/check.py`; on Linux use the
available `python3` interpreter. Each runner checks prerequisites and exits nonzero
on failure. A successful local check is not deployment acceptance.

Test meaningful boundaries and failure paths with synthetic data. Label scaffold
smoke checks honestly; do not claim domain-security coverage before those domains
exist. Keep locked/reviewed dependencies and runtime pins with their owner, document
licences and update/recovery responsibilities as dependencies are introduced.

Live preview/smoke/redeployment checks are explicit separate commands requiring a
verified site/controller. Verify actual observability delivery and independent
recovery before production. Record execution evidence locally, not in this guide.
