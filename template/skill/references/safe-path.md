# Safe deployment path

Use the owning runbooks and keep the applicable checks with the operator's site
configuration. Mark each check verified, pending, blocked or not selected, with
the observed result or reason. Apply the checks to the layer being changed;
maintenance does not require reinstalling proven lower layers. A command exit,
stored receipt or healthy pod alone does not establish a usable service.

The primary path repurposes designated hardware: assess the devices, prepare
verified installation media, guide boot, enroll hosts and build the selected
platform from an independent administration computer. Preserve an existing
installation's data and authority when adopting or extending it.

## 1. Establish scope and a recovery route

- [ ] Resolve the actual controller, operator repository, inventory, network
  ranges and target identities. Inspect the resolved command inputs before a
  mutation. Do not select a site from a checkout name or example address.
- [ ] Establish architecture and connectivity for installation. Inspect routine
  disk and resource details directly once the host is reachable. Select
  supported services and fallbacks with the operator; a GPU, extra worker or
  dedicated resolver is optional. Investigate unexpected hardware before changing
  the agreed outcome.
- [ ] Check the selected outcome contract and that its credential/protocol/client
  integrations have deployable owners. Resolve a known software gap before an
  unnecessary hardware wipe or explicitly agree a narrower first stage.
- [ ] Confirm application-domain ownership and current operator DNS overrides.
  A `.test` fixture, detected VM or second cluster does not silently choose the
  new site's names. Preserve any existing cluster's DNS, CA and administration.
- [ ] For initial installation, designate the wipe-ready machine and protect
  installation, removable and backup media. Verify downloaded media and guide
  the physical boot steps. Seed Wi-Fi through protected prompts when needed.
  For destructive work on enrolled storage, require exact-target authorization
  and verified recoverable backups before proceeding.
- [ ] Preserve independent administration, existing CA identity and recovery
  material before changing access, networking or trust. Pin SSH identities using
  the documented enrollment trust procedure; never silently replace a known pin.

> VM aside: use recorded VM and disk identities for designation. Detach recovery
> disks during OS installation. A virtual console supplies physical boot access;
> a same-host disk or snapshot does not protect against loss of that computer.

## 2. Establish credential custody before consumers

- [ ] Follow [credential custody and delivery](credentials.md): verify the
  controller's actual store and unlock capabilities, independent recovery and
  each selected service's delivery mechanism before requesting secrets.
- [ ] Generate machine credentials where supported. Ask the person for human
  login and recovery/store unlock inputs through protected prompts, explaining
  purpose, order and retry behaviour. Batch ready work to avoid another unlock
  for every playbook. Do not make the person relay generated passwords between
  commands or accumulate independently edited password stores.
  Validate prerequisites and launch the protected prompt in the right directory
  with all non-secret arguments supplied. After entry, check the process result
  and verify the consumer directly without exposing credentials.
- [ ] Keep coordinated typed records and explicit consumer mappings. Separate
  exports need a recovery or handoff purpose; use the portable secrets contract.
  A temporary unlocked session must disclose its authority and lifetime, protect
  its delivery channel, and have an explicit close/revocation check. Do not
  assume an installed keyring package or encrypted file supplies this integration.
- [ ] Prove service pickup and unattended operation, then independent recovery.
  Before adopting a credential change, check every selected consumer. Rotation
  requires positive new-credential and negative retired-credential checks; do not
  claim rotation from a database update or environment-variable change alone.

## 3. Prove the base before dependent applications

- [ ] Verify intended nodes Ready, DNS, management access, persistent storage
  across a workload restart, and applicable host-reboot checks. Reserve resources
  for control-plane, identity and recovery operations before optional workloads.
- [ ] Verify the chosen service names and TLS chain from the actual operator
  computer. Preserve secure cookies and certificate validation. Account for each
  forwarding hop if using a private tunnel; never publish an administrative
  backend or bind to every interface to avoid completing the access path.
- [ ] Run an actual encrypted backup and appropriate restore check with matching
  state and keys. Distinguish scratch integrity, restored authentication and a
  booted replacement. Keep recovery material available outside the live service.

> VM aside: make internet egress, DNS ownership and private-network reachability
> explicit. A URL on the guest's loopback interface is not the operator's browser
> address. Use equivalent checks for physical hosts, VPNs and nested controllers.

## 4. Keep service and authentication boundaries intact

- [ ] Deploy one independently useful service per release/recovery unit. Omitted
  demo applications, certificate downloads, AI or extra DNS must not prevent a
  selected service from starting. Render and check the selected profile, including
  absent optional dependencies, before rollout.
- [ ] Establish Home Access's exact human administrator, recovery and vault-key
  custody before enabling dependent identity features. Follow its documented
  activation gates. Controlled synthetic use requires an explicitly designated
  isolated site and synthetic accounts/data; it does not qualify general use.
- [ ] Separate human account/vault access from application OIDC protocol access.
  Verify issuer, TLS, discovery, token/key endpoints and the actual client route.
  Do not admit application pod IPs, nodes, NAT gateways or whole cluster networks
  to a human operator allowlist as an authentication workaround. An expiring
  exception is still an exception, not the supported deployment mechanism.
- [ ] Trust forwarded headers only from identified proxies, with matching network
  restrictions. Test direct callers and forged forwarding headers. Keep exact
  Nexus subject authorization on every protected route; role membership or a
  successful login redirect is not a substitute.
- [ ] Keep model-management and raw telemetry APIs private. Enforce AI model,
  input/context, output, concurrency and resource limits at the server, not only
  in browser code. Verify the selected consumer and resource use under inference.

## 5. Verify the operator outcome and close temporary authority

- [ ] Follow the [per-service acceptance and shared-sign-in checks](../recipe/docs/installation-verification.md#per-service-acceptance)
  for each selected consumer. Keep missing integration blocked and record explicit
  operator deferrals.
- [ ] Compare Nexus discovery with all selected exposed services under the actual
  domain. Check each active link from the operator's computer; omit agreed absent
  services rather than advertising a route that returns 404. Working node/API
  probes do not qualify an empty or incomplete service inventory.

- [ ] From the operator's computer, verify the selected login and useful task:
  a vault record with recipient access and denial, a protected Nexus view, a
  Grafana data query or a request through the selected AI consumer. Test revoked
  or unauthorized access as applicable. Keep graphical acceptance explicit when
  only HTTP or synthetic checks have been performed.
- [ ] Verify actual log, metric and trace arrival required by the service contract.
  Check that secret values are absent from retained telemetry. Report missing
  coverage separately from observed availability or version freshness.
- [ ] Verify restart/reboot behaviour and applicable independent recovery without
  the original unlocked agent/store or running vault. Deliver credentials through
  a protected retrieval route and confirm the recipient can use it.
- [ ] Remove temporary enrollment rules, sessions and network exceptions, then
  verify the final access policy and working recovery route. Record selected
  versions, configuration owners, service links and remaining limitations in the
  operator repository and Nexus. Keep secrets and operational evidence private.

## Stop conditions and repairs

Stop the affected mutation when a target or disk identity differs, a known pin or
CA changes unexpectedly, recovery is unavailable, authority is missing, or a repair
would weaken authentication, TLS validation or source restrictions. Preserve the
working state, explain the concrete gap and recommendation, and continue safe
independent work. Do not convert a pending decision or elapsed time into approval.

After a failure, inspect what actually changed before retrying. Never regenerate
credentials, reinitialize a repository or repeat formatting to escape an ambiguous
result. Preserve the existing encrypted archive and determine consumer state.
Repeated failure requires a revised diagnosis, not an identical retry loop.

Prefer the maintained component entry points. When a missing capability requires
code, implement a bounded change with a configuration owner, recovery path and
meaningful checks before depending on it. Do not accumulate string-replacement
patches, duplicate services or unconnected secret helpers. Explain substantial
engineering prerequisites; a deployment request is not evidence that they exist.
Hold an unqualified selected service closed or obtain an explicit deferral rather
than claiming completion or silently lowering the agreed target.
