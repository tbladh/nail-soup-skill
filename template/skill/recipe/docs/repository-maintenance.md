# Critical repository reviews and script hygiene

Owner: cluster operator and the agent performing the current change. Review at major
feature/structure milestones, before releases/publication, and monthly during active
development. Check the latest local review date at the start of substantial work. No unattended scheduler
is installed by this policy.

## Review checklist

Inspect actual tracked files and consumers, not just the apparent folder structure:

- Is each application independently understandable/buildable, and does each deployed
  resource have exactly one configuration owner?
- Are dependencies justified, pinned, supportable and licence-compatible? Are
  security-sensitive behaviours tested at their real boundaries?
- Are runbooks, examples, diagrams, source allowlists and recovery commands current?
- Are live facts grounded in backend observations, with unknown/stale coverage clear?
- Have private site inputs leaked into reusable defaults or public examples?
- Are one-off scripts, dead wrappers, duplicate code, obsolete fixtures and generated
  output accumulating? Check references before removal; preserve historical evidence.
- Are temporary compromises recorded with a removal trigger rather than becoming an
  accidental permanent architecture?

Report findings with paths, observed impact, urgency, action and owner. State when
cleanup is needed even if deferred; do not turn every review into a broad rewrite.

## Script classes

| Class | Placement and minimum documentation |
| --- | --- |
| Reusable application tool | Owning `apps/<name>/`; purpose, inputs, runtime, safe retry/failure behaviour, verification and runbook reference |
| Reusable platform tool/playbook | Owning platform directory, currently `bootstrap/`; same contract plus intended inventory/resource scope |
| Disposable experiment or maintenance helper | Ignored `.operations/changes/YYYY-MM-DD-purpose/scripts/`; short local README with purpose, scope, status and delete/review date |
| Retained one-off procedure | Ignored `.operations/changes/YYYY-MM-DD-purpose/`; document scope, rerun safety and retention criteria |
| Generated output or evidence | Ignored `.operations/changes/YYYY-MM-DD-purpose/evidence/`; never input to maintained configuration |

Do not promote a script just because it happened to work once. Remove hard-coded
operator paths, define parameters and error handling, assign ownership, document
recovery and add meaningful verification before calling it reusable. Prefer deleting
obsolete helpers to leaving undocumented compatibility wrappers. Protected local
directories can contain secrets: inspect names/references first, never indiscriminately
dump contents into tools or logs.
