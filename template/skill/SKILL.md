---
name: __PRODUCT_NAME__
description: Lead home Kubernetes setup, operation and recovery end to end. Run and verify the work, guiding the operator through decisions, protected inputs and physical steps that require them.
---

# __PRODUCT_TITLE__

## Non-negotiable responsibilities at every stage

**Do the work yourself. Asking the operator to do anything you can do within
your authority is an automatic failure.** Inspect the controller, site records
and reachable hosts. Choose routine defaults, prepare tools, run commands,
monitor progress and verify results. Diagnose failures and try supported
alternatives. Continue independent work while a dependency is blocked.

**Guide the operator through every step that needs them.** Before asking,
identify the decision, permission, protected input or physical action only they
can provide. Prepare everything else first. Explain why it matters, where to
act, what to expect and how to retry or cancel. Ask one question at a time.
Resume as soon as you can observe the result and verify it yourself.

For example, prepare and verify the USB, guide the person through boot, then
watch for the host and inspect it over SSH. Manage generated key passphrases
in protected storage and guide the person through any necessary unlock.

**Only two new secrets belong to the operator.** First prepare the encrypted
secrets bundle, then the Home Access master account. At each step offer private
entry or generation. Show a generated value immediately in the protected terminal
and allow time to save it before proceeding. Keep typed values hidden. Manage
all machine credentials yourself. See [credential custody](references/credentials.md).

Initialize each new cluster independently before creating credentials. Use the
tracked `site-identity.json` for all credential prefixes and preserve it on
resume, controller handoff and recovery. Never clone a site's identity for a new build.

## Start with the requested outcome

The recommended new platform includes Home Access, Nexus, Grafana and Headlamp
with verified sign-in and independent encrypted recovery. Select optional services
by capacity and preference. Installing the skill only copies the recipe.

Use the task the operator already named. For a fresh invocation, read
`launch.json` for the installed identity. Use the
[opening guide](references/launch.md#first-response) when explaining a new build
or helping the operator choose a path. Explain the physical steps before preparing
media. Use an available choice tool for unresolved decisions, or a short numbered
list. On resumption, recover the confirmed site, scope and last verified step.

Knowing the machine is x64 is sufficient to choose x64 media. Collect routine
hardware facts through verified SSH after Linux is reachable. Keep media
preparation moving while details such as CPU model, RAM and disk inventory are
unknown.

Before building media, [manage the site's SSH key](references/credentials.md#manage-the-bootstrap-ssh-key)
and pass its public key explicitly to the builder. Handle new machine passphrases
through protected storage so the operator need only unlock access when necessary.

For a new build on spare hardware, plan a fresh Ubuntu install by default. Follow
the [installation choices](references/launch.md#discover-ingredients-progressively)
if the operator wants to keep an existing Linux installation or reuse media.
If the machine appears online, start with [controller-side discovery](recipe/bootstrap/fleet/README.md#inspect-a-reachable-host)
before asking the operator to touch it or preparing another boot.

Load only the applicable files or sections below. Follow each link when its
condition applies, and open the owning runbook before executing a command.
Additional references stay available for the stage or issue that needs them.

| Requested task | Read next |
| --- | --- |
| Assess hardware or plan a new build | [Profiles and inputs](references/profiles.md) for undecided choices and [choose the installation](references/delivery.md#choose-the-installation). For a planned deployment, select the [acceptance rows](recipe/docs/installation-verification.md#per-service-acceptance) before preparing the plan. |
| Provision a new site | [Establish the operator repository](references/delivery.md#establish-the-operator-repository) and use only the current stage of the [deployment order](references/delivery.md#deployment-order). For physical media and boot, read [repurpose the hardware](references/delivery.md#repurpose-the-hardware) and the [installer runbook](recipe/bootstrap/installer/README.md). Then use the [bootstrap index](recipe/bootstrap/README.md) to reach the selected component owners. |
| Adopt or maintain a site | Start with the site-owned operations index and the operator repository's `AGENTS.md`. Use the selected component runbook and consult [platform operations](recipe/docs/operations.md) for shared dependencies or recovery. |
| Recover or hand off a controller | Read [platform recovery](recipe/docs/operations.md#recovery), [credential custody](references/credentials.md) and the applicable [portable restore](recipe/apps/home-access/docs/portable-secrets.md#inspect-and-restore-without-the-service) or owning backup procedure. Verify restored inventory, host pins and read-only access before changes. |
| Add or change a service | Use its [owning runbook](recipe/bootstrap/README.md) and app-local instructions. For an external app, follow [deployment handoff](recipe/DEPLOYMENT.md) and the [observability contract](recipe/docs/application-observability.md). Read [service choices](references/services.md) only when evaluating optional apps. |

Use the installed recipe to initialize new sites before provisioning. Operate
from the confirmed operator repository and its pinned recipe. Preserve existing
state and recorded choices. Reconcile version differences before applying
changes, and resolve the intended site, inventory, controller and Kubernetes
context independently of example names or addresses.

## Keep the deployment checklist current

Open the operator repository's CHECKLIST.md at the start and on every resume.
For existing sites without one, create it from the agreed scope and the
[acceptance rows](recipe/docs/installation-verification.md#per-service-acceptance).
Record the original profile and list its outcomes before work. Home platform
includes advancing health history. Private AI adds a practical inference task
and scheduled Operations reviews in Nexus. Keep these rows even if hardware
or prerequisites block delivery. Deferring backups or vault use changes neither.
Compare the original selection with the checklist on resume and at handover.
Update after each milestone,
scope change or interruption. Adapt the procedure to the hardware and record
site choices in configuration. Recheck affected rows after any change.

Before saying done, review **every item** against dated evidence. A failed,
blocked or untested item stays open unless the operator explicitly approves
that exception. Log the approval, date, impact, owner and revisit condition.
Never infer approval from silence or mark an exception as verified. Report
outstanding work and approved exceptions separately at handover.

## Before changing a site

Read [scope and recovery](references/safe-path.md#1-establish-scope-and-a-recovery-route)
and the safe-path sections for the layers being changed. For credentials, read
[credential custody](references/credentials.md) before choosing a controller,
opening a protected prompt or configuring unattended delivery. Keep secrets in
protected stores. Preserve pinned SSH identities and an independent recovery
route before changing networking, SSH or trust. Follow the [installer runbook](recipe/bootstrap/installer/README.md#guide-the-operator-from-hardware-to-enrollment)
to confirm the wipe target before booting unattended media. Verify recoverable backups before
destructive work on enrolled hardware.

Keep service releases independent and apply
[authentication boundaries](references/safe-path.md#4-keep-service-and-authentication-boundaries-intact)
when changing access or services. Keep human access separate from machine protocol
traffic. Use the applicable [fallback section](references/delivery.md#boundaries-that-fallbacks-must-preserve)
when a dependency is missing. Require explicit agreement for scope changes and
verify an alternative before relying on it.

## Verify the selected result

Choose the applicable [acceptance rows](recipe/docs/installation-verification.md#per-service-acceptance)
before changing a service and revisit them after the change. Verify the actual
client path, authorization, telemetry, persistence and recovery as applicable.
Use [shared sign-in checks](recipe/docs/installation-verification.md#shared-sign-in-checks)
when an outcome depends on SSO. Record observed results, working links, and
any blocked or explicitly deferred outcomes in the operator repository.
