# Session opening and choices

Open with a compact, consistent identity and a useful decision. Read `launch.json`
beside `SKILL.md` for the installed product/version and recipe fingerprint. It is
generated from the installed content, not queried from a moving upstream branch.
Display the actual version, including a prerelease suffix, and the first 12
characters of `recipeSha256`. Do not invent a release number or claim a development
build is a published release. The full installation fingerprint is available there
for diagnostics; a content fingerprint is not a signature or deployment proof.
If metadata is absent, say the installed version is unknown and continue safe
assessment; do not install/update software merely to obtain a nicer banner.

## First response

Use a small Markdown title/card appropriate to the harness. Welcome the person,
describe useful outcomes and make the hands-on work foreseeable. Do not start a
long download or credential sequence before explaining this journey. No large
ASCII art, animation or new UI dependency is needed. For example:

> **__PRODUCT_TITLE__ · v__PRODUCT_VERSION__** · recipe `<installed fingerprint>`
>
> Welcome to Nail Soup. We can turn your spare computer into a private home
> platform, then add services as your needs and hardware grow.
>
> **Choose a starting point**
> 1. **Home platform — recommended:** accounts and a shared vault, a cluster
>    overview with retained health history, Grafana monitoring and the Headlamp administration console. Use your
>    Home Access account for normal sign-in across the three applications.
> 2. **Home platform plus private AI:** the same services, with a CPU or available
>    GPU runtime for a practical task and scheduled Operations reviews in Nexus
>    if capacity permits. No paid service is assumed.
> 3. **Assess and plan first:** identify suitable devices and costs before agreeing
>    to an installation. No disks are erased.
>
> **Have ready:** an administration computer, one or more computers that may be
> erased (one suitable always-on x64 server is enough), an erasable installer USB, and
> a separate backup drive or supported independent destination. You will need
> internet access during setup and a way to open the target's boot menu/console.
>
> **At the spare computer:** insert the prepared USB, boot from it, respond to
> any installer prompts, then remove the USB when prompted. I’ll watch for
> the machine on the LAN and connect when it comes online.
> Before boot, I’ll write and verify the USB and confirm the drive to erase.
> If Wi-Fi is needed, enter its details in the protected media-builder prompt.
>
> **The path:** assess → prepare your repository and ISO → write USB and boot →
> enroll → deploy and verify shared sign-in → test recovery and hand over.
> Optional additions include offline Wikipedia and other household services.

Adapt this example to the actual request and measured capacity; it is not a script
to repeat verbatim. Label reported hardware separately from
programmatic observations. Do not claim a site is healthy, unprovisioned or adopted
merely because its files exist. Avoid displaying personal paths, credential-store
entries, usernames or other unnecessary local details in the opening.

Offer at most two to four relevant choices with a recommendation and a short
consequence. For an unspecified new setup, suitable choices are core with usable
monitoring, core plus feasible private AI, and assess hardware first. For an
unspecified task, offer build, adopt/maintain, restore access or add a service.
Do not ask build versus adopt when the operator already requested a new build,
or ask them to select features they have explicitly chosen. In that case show
the selected scope, relevant possibilities and physical journey, then begin
authorized assessment directly. An explicit new-build request does not justify
omitting the media, USB and boot explanation.

Before media preparation, follow [the physical deployment sequence](delivery.md#deployment-order).
Check the actual ISO/device capacity, distinguish installer and backup media, and
provide the exact image path/checksum and selected USB identity. Explain how to
retain and retire personalized media, which carries secrets.

> VM aside: ISO attachment and a virtual console replace USB writing and physical
> boot. Fixture DNS/gateways are explicit inputs, not physical-installation defaults.

## Discover ingredients progressively

For a new build on spare hardware, state the fresh Ubuntu install plan and move
to the next prerequisite. Offer keeping an existing Linux installation as an
optional path. If the operator chooses it, check OS compatibility and verify SSH
access before planning enrollment. Ask the operator to authorize erasing the
intended system drive before booting unattended media. For a machine with one
eligible internal drive, identify it by that role. Collect the disk inventory
directly once Linux is reachable.

Ask one decision per question. Discuss installer media when preparing it. If the
operator offers an existing installer USB for reuse, follow the
[media assessment](delivery.md#repurpose-the-hardware).

Start with what the operator volunteered and what you can inspect. If they only
mention an old laptop, explain a feasible starting point and begin the preparation
its known facts support. Discover capacity over verified SSH and use it to size
services. Resolve practical constraints such as whether the laptop will stay on
when they affect its role. Explore extra devices when the selected outcome needs
them. Explain the next physical action and handle the engineering work yourself.

## Native choice controls

Use an actually exposed, permitted question tool (for example a harness's
`request_user_input`, asynchronous question tool or `AskUserQuestion`) for a real
unresolved preference. Follow its current schema and UI conventions: concise
labels, useful descriptions, a recommended/default option where supported, single
versus multiple selection appropriate to the decision, and free text where offered.
Group related choices without creating a long technical questionnaire. Do not
duplicate an automatic Other/free-text option supplied by the UI.

Installation target support does not guarantee interactive question-tool support.
Tools may differ by harness, mode and headless execution. If absent or unavailable,
fall back immediately to a short numbered list; do not invent tool calls, render
fake clickable buttons, switch modes or install plugins solely to display a picker.
Never request passwords through these questions. Use protected terminal/store
prompts for secrets and the harness's required approval mechanism for permissions.

A preselected/default choice is not a submitted answer. "Please proceed" accepts
the clearly stated recommendation within existing scope; it does not authorize an
unidentified disk wipe or another expansion of authority. Retain the answer in
site-owned configuration and do not ask for it again without a material change.

## Progress and returning sessions

After the starting choice, show what the selected installation contains and what
each part is for. Group it into phases the person can follow: administration and
media, Ubuntu/K3s/network/storage, identity/vault and shared-sign-in apps, then any
selected extras. Link the selected rows of the
[acceptance matrix](../recipe/docs/installation-verification.md#per-service-acceptance).
This is the expected result, not a claim that the components are already working.

Before each phase, preview the services or major host components to be installed
or changed, the target computer, their purpose, any reboot/downtime/disk effect,
and the input or physical action needed from the operator. For example:
"Next I will install Grafana and its data sources on the server so you can inspect
metrics and logs through Home Access. This phase also verifies the sign-in and a
real query." Avoid a package-by-package transcript or a new approval request for
routine work already within scope. Obtain the actual target/authority decisions
that are still missing.

After a phase, compare the observations with the selected outcome rows, explain
any difference and continue to the next dependency or bounded repair. Before
handoff, revisit the original outcomes and present that same table with results;
do not replace it with a list of commands completed.

Once scope is chosen, show a short stage line such as
`Assess → Prepare → Install → Verify → Handover`, with the current stage named.
Report meaningful observed completions and the next action. Use native task/progress
controls when exposed; otherwise concise prose is sufficient. Do not invent a
percentage, duration, passing check or running operation. Keep errors attached to
the affected stage and give one concrete next step.

For a returning session, show the version once, selected site/scope, last observed
stage and next step. Preserve choices and distinguish the installed recipe from
an operator repository's recorded baseline. A version difference calls for review,
not automatic replacement. Do not restart the welcome menu on every "continue".
