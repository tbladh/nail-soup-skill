# Installation and deployment

Nail Soup helps build, adopt, operate and recover a private home platform using the
operator's available hardware. Its recommended core is a small Kubernetes
installation, Home Access for identity/shared secrets, Home Nexus for operational
visibility, Grafana monitoring and the Headlamp administration console. Normal
access to the latter three uses Home Access SSO, verified separately for each app.
Optional services are chosen around needs, capacity and recovery requirements.

Use [service sign-in guidance](../recipe/bootstrap/home-access/service-sso.md) to
inventory the selected services, choose their identity/authorization boundaries
and explain the first screen. Register one consumer at a time, verify a fresh
browser callback and effective role, and establish useful shared Grafana defaults.
SSO capability, configured SSO and tested SSO are distinct; retain pending checks.

## Install the skill, then select the site

Install from a reviewed checkout or trusted immutable archive using `install.sh`
or `install.ps1`, selecting the intended harness. These installers copy the skill
and recipe; they do not provision hosts or deploy Kubernetes. Restart the harness
session if needed, select Nail Soup, and state whether the task is a new installation,
an existing-site change, handoff or an optional application.

Keep site inventory, credentials, data and operational history outside the installed
skill directory: replacing a skill replaces that directory. Establish an operator
repository before provisioning and run component commands from its root. Use a
consistent recipe version; do not fetch moving upstream scripts during deployment.

## Establish the operator repository

For a new installation, run the installed recipe's initializer with the operator's
chosen new directory, site name and application domain:

```sh
python3 <installed-skill>/recipe/bootstrap/controller/init-site.py \
  --destination <operator-repository> --site-name <site-name> --domain <application-domain>
```

The initializer verifies the rendered recipe's content manifest, copies the apps,
bootstrap scripts, configuration examples and runbooks into a separate Git repository,
and records the upstream file hashes in `.recipe-origin.json`. It writes a README,
generates and stages a unique `site-identity.json` for the first commit, and writes a
site-choice document and exclusions for local state, credentials and generated
artifacts. It creates no remote, commit, credential or infrastructure and refuses
an existing destination. An interruption after reserving the new directory retains
an incomplete marker for inspection; it never merges a retry over that tree.

This repository is the site's operating source of truth. Keep ordinary site
configuration in its owning versioned files, local operational records under
ignored `.operations/`, transient controller state under ignored `.local/`, and
secret values/recovery archives in protected stores. `SITE.md` records choices;
it does not configure every playbook. Resolve each component's actual inputs and
inspect targets before mutation. Preserve independent offline recovery custody.

Reuse the requested directory and site name. For a new site with no preference,
choose a descriptive name and an unused directory in the intended workspace.
Resolve any ambiguity about an existing site before creating another. Use the actual
checkout and selected inventory, not a directory inferred from a component's name.
DNS defaults such as `home.apps.home.arpa` may be retained or explicitly changed.
Use [the naming and coexistence rules](profiles.md#names-and-coexistence): a test
suffix is an explicit site choice, not an automatic consequence of another cluster.
Internal identifiers such as the `platform-system` namespace, `nail-soup/telemetry`
label and `NAIL_SOUP_WINDOWS_PYTHON` integration variable are component contracts,
not required operator names. Preserve them unless their complete implementation is
deliberately migrated. Use an explicit site-specific SSH key path for separate
installations; a default key filename is not a site-selection mechanism.

Skill updates replace installed instructions/recipes, not the operator repository.
Review upstream changes against the recorded baseline and merge them deliberately.
Do not silently recopy application source over operator changes. Existing sites
retain their repository, access, history and identities. Repository creation is an
acceptance condition; working only inside a replaceable skill directory is incomplete.

## Choose the installation

Start with an always-on x64 server, an external administration computer, a trusted
LAN and independent encrypted recovery storage. A GPU, separate workers, Pi or NAS
are not required for the core. Review [profiles and fallbacks](profiles.md) before
settling the stack; use [service choices](services.md) only when adding applications.

| Scope | Components and owner |
| --- | --- |
| Base | Ubuntu Server; Python/OpenSSH/Ansible controller tools; K3s/containerd, service DNS/networking and local persistent storage; host/cluster bootstrap owners |
| Operational core | LAN DNS, Traefik ingress/TLS, independent CA custody, encrypted backup/restore, Home Access and Home Nexus; owning platform concerns and applications |
| Selected profiles | Grafana/Loki/Mimir/Tempo/Alloy, Headlamp, model gateway/runtime integration, supported NVIDIA enablement, standalone secondary DNS; separate component owners |
| Additional applications | Operator-selected software/data, such as Kiwix; independent application repository and pinned release with platform integration |

Select model servers/catalogues and service origins explicitly. GitOps adoption,
new storage backends, CPU/alternative-GPU runtimes and third-party applications need
their corresponding configuration owner and verified integration; their availability
is not implied by choosing an option. No automatic public exposure or cloud fallback.

## Deployment order

Carry the applicable [safe-path checks](safe-path.md) through this sequence.
Repurposed physical hardware is the primary target; virtual-machine notes describe
equivalent media, console and networking actions. Preserve the same target, trust,
access and recovery checks in either environment.

For a fresh install, explain the required equipment before beginning preparation:
one or more designated wipe-ready computers, an independent administration
computer, an erasable installer USB of sufficient capacity, a separate backup
destination and internet access. Establish Ethernet or protected Wi-Fi setup and
boot-menu/console access. The operator inserts and boots media; the agent prepares
and verifies the ISO, writes and verifies the USB, then discovers and enrolls the host.
Confirm the USB before flashing and the intended system drive before booting
unattended media. Use the [installer guidance](../recipe/bootstrap/installer/README.md#guide-the-operator-from-hardware-to-enrollment)
to resolve any ambiguity about what the installer may erase.

If the operator chooses to keep the current Linux installation, check that it
meets the host prerequisites and use [verified SSH access to inspect it](../recipe/bootstrap/fleet/README.md#inspect-a-reachable-host).
Skip media preparation and begin enrollment once the host is suitable.

Before secret entry, select and test the controller's
[credential path](credentials.md). Native Linux must not be sent through a
macOS/Windows-only helper. Guide protected terminal steps or prepare the required
adapter, keep independent password-encrypted recovery exports, and verify every
selected unattended consumer. Do not equate encryption of a stored value with
working delivery or recoverability.

For an existing site, first perform read-only inventory/context/access checks, then
enter at the layer that needs changing. Do not repeat host installation or rebuild
healthy nodes. For a new site, use this dependency order:

| Stage | Action and acceptance |
| --- | --- |
| 1. Assess and select | Prepare from known site inputs and confirm the architecture needed for media. Collect CPU, RAM, disks, network and accelerator facts directly once the target is reachable. Agree services, resource reservations and fallbacks from those facts. Record selected inputs in site configuration. |
| 2. Establish independent administration | Prepare controller dependencies, pinned source and SSH trust, protected bootstrap credentials and offline recovery. Keep access available without Kubernetes, DNS or Home Access. |
| 3. Prepare media, boot and enroll | Verify/download architecture-appropriate Ubuntu media, build the private ISO, confirm the erasable USB and write it. Confirm the wipe target before guiding the boot menu, installation, media removal and first boot. Discover the intended hardware, pin SSH keys and verify administration. Wi-Fi-only targets use protected SSID/password prompts in the media builder. |
| 4. Establish Kubernetes | Select the always-on control plane explicitly; install K3s, then selected workers. Check node readiness and service networking/DNS. Do not assign a sleeping laptop a permanent critical role by inference. |
| 5. Establish LAN access/storage | Configure or integrate LAN DNS, reservations, ingress and HTTPS; retain existing CA/trust where appropriate. Test names before router adoption. Verify persistent storage and preserve the independent controller route. |
| 6. Establish recovery/observation | Configure encrypted datastore-plus-token and selected data backups; verify restore. Set collection/retention/access for chosen telemetry before accepting app integrations. Missing coverage remains visible. |
| 7. Deploy Home Access | Bootstrap the exact human administrator, verify trusted HTTPS/password login and independent state/key recovery, then explicitly enable the vault. New online shared secrets belong here; offline CA and sole recovery keys do not. |
| 8. Complete Grafana and Headlamp SSO | Register separate clients and roles, verify machine protocol trust, then the actual browser flows. Grafana must display real telemetry through Home Access SSO; Headlamp must display the cluster and execute an authorized reversible task as the exact human Kubernetes subject. Native credentials and shared service accounts do not complete these rows. |
| 9. Deploy Home Nexus | Connect Home Access SSO and exact subject policy. Verify anonymous/unapproved access denial, discovered health/topology, every selected exposed service under the actual domain, working links and recovery references. Baseline observation does not require an LLM. |
| 10. Add selected services | Deploy optional model services, extended observability, backup DNS or household applications after their dependencies. Pin releases, resource budgets, authentication, backup and restart behaviour. |
| 11. Qualify and hand over | Show separate verified/blocked/deferred rows for every selected result, including Grafana SSO and Headlamp SSO. Verify restart/reboot, persistence, authorization, actual telemetry and applicable restores. Export/restore selected controller secrets without live vault dependency, then prove access using the restored identity. Leave site-owned runbooks and evidence. |

Use [the bootstrap index](../recipe/bootstrap/README.md) to select the owning
runbooks rather than inventing a monolithic install command. For identity and Nexus,
read their respective application `AGENTS.md` and release instructions. Use
[installation verification](../recipe/docs/installation-verification.md) for acceptance.

## Choices, prompts and progress

Present a recommended path using the discovered hardware and the operator's goals.
Explain the tradeoff in household terms: availability, capacity, data protection,
maintenance and cost. Choose routine technical details from the pinned recipe
and generate internal identifiers. Bring each material site decision to the
operator when it affects the work. Retain the answer and defer optional-service
choices until the core is usable.

For a material choice, give a short recommendation, the consequence of accepting
it and a feasible alternative. Distinguish required decisions from optional ones;
offer to postpone optional services. Summarize the selected plan before its first
destructive step, naming the device and data affected. Do not repeatedly ask for
the same decision when the target and scope have not changed.

Derive required inputs from site records, local inspection or verified remote
access where available. Request a missing field only when the selected workflow
uses it and the operator is the available source.

Continue authorized work through checks, retries and successive installation
stages. Do not stop merely to ask whether to proceed. Ask when a material choice,
physical action, protected unlock or new destructive authorization is actually
required. Honor existing approvals within their exact scope. Batch host actions
that genuinely require elevation; avoid permanent broad administrator access as a
shortcut. A status message is not a request for another approval.

Preflight pinned access, the credential store and the host's sudo implementation
before opening one clearly titled private prompt. If Ansible times out at sudo,
check prompt compatibility and select a verified executable in host inventory.
Explain the machine unlock separately from USB elevation, backups and account
enrollment. Reuse a bounded, site-specific session for approved phases while
valid. Check the pinned identity and changed boot ID after reboot. On expiry
or cancellation close temporary access and verify it no longer works. Resume
from the checklist without replaying disk preparation. Never cache the human
passphrase. Explain any fresh unlock and offer retry or cancellation.

Warn about Windows drive letters and format prompts before flashing. Decline
formatting. After installation recheck discovery and site-key login even if
the installer used the same address. Preserve earlier key observations.

Minimize secret-entry sessions. Generate distinct machine credentials through the
chosen protected store where supported; explain and request the store/archive
unlock and human administrator password at the appropriate time. Do not make the
operator invent and retain a sequence of service passwords by hand. Verify the
store and its consumers first; if that integration is unavailable, state the
limitation and prepare the protected alternative before requesting input.

For each operator action state what to do, where to do it, why it is necessary,
the expected result and how to retry or cancel. Explain repeated unlock prompts.
Keep the next required action clear instead of presenting a long technical menu.
On a headless controller, prepare an appropriate terminal or browser-testing path;
do not assume a graphical desktop or disable TLS validation to bypass missing UI.

Report stages using observed results: completed, running, blocked or unverified.
State what remains and whether the operator needs to act. A healthy pod is not a
verified login, and a scratch restore is not a recovered replacement machine.
After a failure, identify the failed step, preserve completed work and give one
concrete recovery action. At handoff, show service links, credential/recovery
locations without values, remaining limitations and the next maintenance action.

Describe granted access separately from the action used to test it. A successful
read-only SSH check with an administrative key still hands over administrative
authority. Show the recipient, target, privileges and revocation procedure before
sharing; explain that an archive password or expiry does not revoke a copied key.

## Repurpose the hardware

Prepare the controller and media, discover and enroll the host, and run checks
directly. The operator supplies decisions, protected inputs and physical actions.
Keep controller-side work moving when the target is offline.

1. Identify the intended machine, data to preserve and network options. Prepare
   the controller while the machine is offline. Confirm the architecture needed
   for media from existing evidence or a trusted read-only inspection. Ask for
   the architecture only if it remains unknown and blocks choosing the image.
   Collect routine disk inventory after enrollment. Resolve a disk distinction
   before boot only if it affects what the installer is authorized to erase.
2. Locate/download and verify the appropriate Ubuntu base image. If the operator
   offers an existing installer USB for reuse, use the
   [read-only media assessment](../recipe/bootstrap/installer/README.md#build-seeded-wi-fi-media)
   to check boot files and assess the Wi-Fi seed separately without showing
   credentials. Treat the seed's credentials as unverified until the operator
   confirms they still match the site or Wi-Fi association is observed. Use the
   verified media if suitable. Otherwise, install or prepare
   missing controller tools using a suitable local environment, such as WSL on
   Windows.
3. [Prepare and verify the site key](credentials.md#manage-the-bootstrap-ssh-key).
   For reused media, verify the embedded public key matches the site key.
   When building a tailored ISO, prepare the pinned age CLI and open a protected terminal for
   `python3 bootstrap/installer/build-installer.py --public-key SITE_KEY.pub --cluster SITE --bootstrap-bundle INSTALL.secrets.age --wifi --base BASE --output OUTPUT`.
   Omit `--wifi` for Ethernet. Explain the [bundle choice](credentials.md#two-operator-secrets) and any Wi-Fi
   prompts before they appear. The operator types secrets there, never in chat.
   Seeded Wi-Fi becomes the default boot entry; manual Wi-Fi recovery remains.
4. Identify the USB, state what flashing erases, and run the
   [controller-side image writer](../recipe/bootstrap/installer/README.md#write-the-installer-usb).
   Give concrete insert, boot-menu and USB-removal
   steps for the operator's machine. Do not assume one firmware key works everywhere.
5. After boot, or immediately if the target already appears online, use the
   [fleet discovery workflow](../recipe/bootstrap/fleet/README.md#inspect-a-reachable-host)
   from the controller. Verify and pin the SSH identity as appropriate, then
   collect hardware facts directly and select roles.

An unfamiliar Wi-Fi adapter, missing utility, changed interface name or required
password prompt is a diagnosis/adaptation task. Inspect capabilities and errors,
prepare supported drivers/media or offer a compatible temporary network adapter,
then retry the relevant stage. Enterprise/static/captive-portal networking needs
appropriate verified configuration. Explain genuine unsupported capabilities or
physical steps precisely; continue independent work instead of acting helpless.
Do not weaken security or silently substitute another wipe target to keep moving.

Personalized Wi-Fi media contains recoverable credentials. Keep ISO/USB/staging
and installer logs private, outside Git and replaceable skill folders. Never embed
private SSH keys, cluster join credentials or sole vault/CA recovery material.
Use [the installer runbook](../recipe/bootstrap/installer/README.md) for flags,
retries, interface discovery and device qualification.

## Boundaries that fallbacks must preserve

Do not substitute unencrypted backup, public administration endpoints, unpinned
SSH trust or online-only recovery to compensate for missing hardware. If a necessary
input is absent or points to another installation, resolve it before applying changes.
Do not request secret values in chat; explain protected terminal/credential-store
prompts and distinguish bootstrap, login, archive and target-key passwords.

An exported file's password protects transport/storage; it does not lease the target
credentials inside it. Vault import does not automatically reconfigure consumers or
rotate their credentials. Follow [portable handoff](../recipe/apps/home-access/docs/portable-secrets.md)
and verify actual delivery/target access before retiring previous sources.

Installer success proves instruction/recipe installation only. A deployment is accepted
through its measured checks; one site's outcomes do not establish another site's
readiness. Keep qualification evidence in site-owned records and retain the independent
recovery route throughout changes.

## Use one outcome contract

Use [the per-service acceptance matrix](../recipe/docs/installation-verification.md#per-service-acceptance)
as the delivery contract. Derive its rows from the agreed scope and retain one
site-owned status table: outcome, URL, authentication mode, observed task,
verification/recovery evidence and blocker or explicit deferral. Revisit that
same table after each phase and at handoff; do not maintain a second checklist
that can quietly lose a service.

The recommended new platform includes Grafana SSO and Headlamp SSO. A smaller
scope is valid by agreement. Use planned, in progress, blocked, verified or
deferred by operator; an unmet requirement remains visible. A native login,
404 or pending browser check cannot make an SSO row green. Do not list an
undeployed service as a working Nexus link.

Follow [the shared-sign-in checks](../recipe/docs/installation-verification.md#shared-sign-in-checks)
and each client's owning runbook. Keep controlled functional testing, general
release, API verification and human graphical acceptance distinct. An unmet
production gate does not erase useful test evidence, but it does not authorize
real credentials or relaxed ingress either.

## Grafana access and recovery

Do not end a selected monitoring installation with "browser access is not
configured." The selected monitoring outcome includes Home Access SSO unless the
operator explicitly agrees a different scope. Use a protected site-specific HTTPS
route and verify the shared-sign-in checks in the acceptance procedure.

A native login can be used for restricted staging or emergency recovery; label it
as such and keep the SSO row blocked. It does not complete the recommended outcome.
A loopback-bound SSH/Kubernetes port-forward can support limited administration.
Start the forward, verify it from the operator's actual computer, and close
temporary test forwards after use. Document how to reopen any needed for recovery.
A Linux-controller localhost URL is not the Windows
browser's localhost. Keep each forwarding hop explicit; never bind to all
interfaces as a shortcut. Preserve HTTPS origin and secure-cookie behaviour; an
HTTP backend port-forward is not sufficient when the deployment requires HTTPS.

For restricted native HTTPS access, use the renderer and acceptance procedure in
`recipe/bootstrap/observability/README.md`. `grafana-ingress.py` takes the chosen
origin and exact operator source networks; `observability-build.py` takes matching
Grafana and allowed embedding origins. Verify native credentials against the
existing database before publication; changing initial-password environment
variables does not reset an already initialized Grafana account. This renderer
does not configure SSO. A deployable client registration, role policy, trusted
protocol route and verified Grafana integration are separate prerequisites.

Keep raw Loki/Mimir/Tempo endpoints private. Do not enable Grafana anonymous access
or put credentials in the URL. Privately deliver generated credentials and verify
the receiving person can retrieve them; a store path alone is not delivery. Keep
native emergency credentials separate from the normal SSO account. Preserve the
authentication used by provisioners and backup jobs until their replacement has
been verified; enabling SSO must not disconnect those consumers.

## Headlamp access

Use `recipe/docs/headlamp.md` and `recipe/bootstrap/headlamp/README.md`. The owning
sequence is client registration, additive Kubernetes OIDC trust, then the native
Headlamp deployment and route. Inspect current ownership before reconciling; retain
the independent client-certificate/SSH controller and verified datastore/token
backup through the API restart.

Use an explicit human subject and the intended Kubernetes binding. Headlamp's own
service account must not supply shared cluster administration. Verify the public
origin, callback, issuer/audience, expiry and actual Kubernetes permissions as well
as the browser sign-in. A 404 is an absent/broken route to diagnose, not a completed
or deferred feature. If Headlamp is excluded by an agreed smaller scope, state that
choice and omit its active service link.

## Health history and private AI

Apply the [Nexus history and review procedure](../recipe/docs/nexus.md#history-and-operations-reviews)
for every home platform. Verify history even with AI disabled. For private AI,
exercise both the selected task and the scheduled reviewer.

### AI without a cluster GPU

Recommend a feasible runtime instead of treating absent GPU
hardware as a reason to stop. A small quantized CPU model is a starting point for
bounded tasks. Reserve resources for Kubernetes, identity and backups; bound model
context/concurrency and measure actual resident memory and first/warm latency.
Small-model inference does not establish the quality needed for security advice.

Use the CPU profile in `recipe/bootstrap/ai/cpu-inference.py` when it fits. Select
an immutable image and model digest before use, keep the management API private,
and test the actual consuming application. Follow its deployment/verification
instructions; a missing consumer/tokenizer adapter remains work to implement and
verify, not permission to fabricate a healthy review. Do not deploy GPU-only
manifests after merely removing a GPU resource request.

An existing inference host is another option if the operator chooses it. Discover
the actual available accelerator and runtime; do not infer availability from a
model number or install host drivers/reconfigure an occupied GPU without consent.
Define the exact source, destination, port, authentication, allowed models/data,
timeouts and revocation. Test access denial and outage behaviour. In an isolated
lab, a host bridge is a deliberate network exception requiring its own narrow
policy; never remove private-address/WAN isolation to make it work. No silent
paid/cloud fallback. Preserve a CPU or unavailable state when that host is offline.
