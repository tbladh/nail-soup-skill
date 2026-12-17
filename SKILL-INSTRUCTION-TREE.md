# Nail Soup instruction tree

Start from [SKILL.md](template/skill/SKILL.md) and follow the operator's task.
Each branch shows the next reading. Open the linked sections as their triggers
apply. Use the site-owned repo and its pinned recipe for site work. The
[inventory](INVENTORY.md#installed-size-and-reading-weight) measures the available files.

```mermaid
flowchart TD
  Root["SKILL.md<br/>Choose the requested task"]
  Root --> Start["Fresh invocation<br/>launch.json for installed identity"]
  Root --> Resume["Resumed task<br/>Restore site, scope and last verified step"]
  Start -. new build or undecided scope .-> Opening["launch.md ? First response"]
  Start --> Select{"Task"}
  Resume --> Select
  Select --> Assess["Assess or plan<br/>Profiles for open choices ? Choose the installation"]
  Select --> Build["Provision<br/>Establish the repository ? Current deployment stage"]
  Select --> Maintain["Adopt or maintain<br/>Site operations index ? Owning runbook"]
  Select --> Recover["Recover or hand off<br/>Recovery ? Credential custody ? Selected restore procedure"]
  Select --> Deploy["Add a service<br/>Owning runbook or external app handoff"]
  Build --> Site["Operator repository<br/>AGENTS.md and pinned recipe"]
  Maintain --> Site
  Deploy --> Site
  Recover --> Site
  Site --> Change["Before a change<br/>Select acceptance rows ? Apply scope and relevant safety checks"]
  Scope["safe-path.md<br/>Custody, trust, service boundaries or recovery as applicable"] -.-> Change
  Change --> Owner["Read the current component procedure<br/>Open fallback detail if a dependency fails"]
  Owner --> Verify["Revisit the same rows<br/>Record observed results and unresolved outcomes"]
```

## Read when the task calls for it

| Trigger | Next reading |
| --- | --- |
| New build or an unresolved starting choice | [Opening example](template/skill/references/launch.md#first-response), then [profiles](template/skill/references/profiles.md) and [choose the installation](template/skill/references/delivery.md#choose-the-installation). Use the [native choice controls](template/skill/references/launch.md#native-choice-controls) section if an unresolved decision needs a selector. |
| Prepare media, boot or enroll | [Establish the repository](template/skill/references/delivery.md#establish-the-operator-repository), the current [deployment stage](template/skill/references/delivery.md#deployment-order), [physical steps](template/skill/references/delivery.md#repurpose-the-hardware), and the [installer runbook](template/skill/recipe/bootstrap/installer/README.md). Then select the next owning guide from the [bootstrap index](template/skill/recipe/bootstrap/README.md). |
| Work on an existing site or resume deployment | Use the site's operations index and `AGENTS.md`. The [recipe guidance](template/skill/recipe/AGENTS.md) shows its starting rules. Confirm the site and recipe identity. Open the component guide for the stage being changed. Consult [platform operations](template/skill/recipe/docs/operations.md) when shared dependencies or recovery matter. |
| Select credential custody, open a protected prompt or configure unattended delivery | [Credential custody](template/skill/references/credentials.md) and the [applicable custody checks](template/skill/references/safe-path.md#2-establish-credential-custody-before-consumers). |
| Hand off or recover with SSO unavailable | [Platform recovery](template/skill/recipe/docs/operations.md#recovery), [credential custody](template/skill/references/credentials.md) and the [selected restore procedure](template/skill/recipe/apps/home-access/docs/portable-secrets.md#inspect-and-restore-without-the-service). Verify restored target identity and read-only access. |
| Change Grafana, Headlamp, or AI | Use the [component index](template/skill/recipe/bootstrap/README.md). If a dependency is unavailable, see [Grafana recovery](template/skill/references/delivery.md#grafana-access-and-recovery), [Headlamp access](template/skill/references/delivery.md#headlamp-access) or [AI without a cluster GPU](template/skill/references/delivery.md#ai-without-a-cluster-gpu) as applicable. Read [shared sign-in](template/skill/recipe/bootstrap/home-access/service-sso.md) when configuring it. |
| Add an app or change application code | Use the owning runbook and scoped guidance for [Home Access](template/skill/recipe/apps/home-access/AGENTS.md) or [Nexus](template/skill/recipe/apps/home-nexus/AGENTS.md). External apps use the [handoff](template/skill/recipe/DEPLOYMENT.md) and [observability contract](template/skill/recipe/docs/application-observability.md). Read [service choices](template/skill/references/services.md) only to evaluate optional apps. |
| Plan or execute a site change | Select [the acceptance rows](template/skill/recipe/docs/installation-verification.md#per-service-acceptance) beforehand. Apply [scope and recovery](template/skill/references/safe-path.md#1-establish-scope-and-a-recovery-route) and the relevant safety sections. Afterward, use the same rows, including [shared sign-in checks](template/skill/recipe/docs/installation-verification.md#shared-sign-in-checks) where applicable. |

Repository maintainers have a separate authority path through the root
`AGENTS.md` and its editor bridges. Harness metadata can support discovery without
being read as a runbook. Nexus's review prompt is consumed by its runtime reviewer.
These paths are included in the inventory with their own reading weights.
[Repository guidance](AGENTS.md) · [Harness metadata](template/skill/agents/openai.yaml) · [Nexus review prompt](template/skill/recipe/apps/home-nexus/src/review_prompt.txt)
