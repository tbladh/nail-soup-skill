# Installation verification

Use a separate inventory, controller state, SSH pins, CA, credentials, cluster
tokens, DNS configuration and backup destination for an isolated installation.
Keep routing and names separate from any existing household cluster. Internet
access for verified downloads does not require joining the existing cluster.

Before a destructive step, identify the exact machine and disk, obtain explicit
wipe-ready designation and preserve needed data. Repeat that approval before
reinstalling an enrolled machine. Never silently replace a known SSH host key.

## Working checklist

Keep CHECKLIST.md in the site repository. Before starting and whenever resuming,
review every selected outcome. Add each service and integration below as its own
item. Check it only after recording dated observations and the client path.
Reopen stale evidence after changes. Keep failures visible. Only explicit
operator approval can make an outstanding item an exception. Record the date,
decision, consequence, owner and revisit condition. Review all items again
before handover. Any other open item means incomplete delivery.

## Acceptance sequence

1. Validate site inputs, selected components, controller dependencies and pinned
   artifacts. Preview hardware identity, disk selection and network ranges.
2. Generate media from verified upstream images. Verify the intended removable
   destination. Keep credential-bearing images private and out of Git.
3. Boot and install. Verify disk exclusion rules and capture useful private
   diagnostics. Exercise the wired path and any selected Wi-Fi interaction.
4. Verify host identity, pin SSH keys and collect hardware facts. Select roles
   explicitly and verify independent controller administration.
5. Install K3s and selected applications. Check node readiness, service DNS,
   persistent volume survival after pod restart, trusted HTTPS, explicit
   administrator login and authorization. Verify the per-service outcomes below;
   a general login check cannot replace a selected application's SSO acceptance.
6. Reboot and check node health. Independently redeploy each selected service.
   Verify actual log, metric and trace arrival. Check interruption and safe retry.
7. Back up the datastore and matching token together, plus selected application
   data. Test restoration and controller recovery with cluster SSO unavailable.
8. Repeat installation and recovery using the same recorded version and separate
   site inputs. Do not rely on an installation path that requires undocumented
   controller state or manual repairs.

Keep version, site-input references, outcomes, manual interventions and unresolved
failures in operator-owned records. Keep secret values in protected stores. A
successful media build or skill installation does not establish cluster readiness.

For isolated synthetic qualification, use each application's controlled integration
stage and retain its operator/client restrictions. Runtime activation for a test
does not establish general release readiness. Record successful functional checks,
missing application capabilities and remaining release gates separately; do not
silently expand ingress or migrate real secrets. Record applied adaptations and
the version actually tested; verify installation and recovery repeatability with
those tools before acceptance.

## Per-service acceptance

Retain the selected rows with their actual URL, observed result and remaining
blocker. Use verified, pending, blocked or explicitly deferred by the operator;
do not remove a failed row from the handoff. Smaller scopes are valid only when
agreed, and an undeployed service must not appear as a working navigation link.

| Selected result | Required observation from the operator's computer |
| --- | --- |
| Home Access identity and vault | Trusted password login, identity/lease management and usable vault controls; synthetic record/sharing/revocation checks and independent state/key recovery. |
| Home Nexus via Home Access SSO | Correct human subject, unauthorized/anonymous denial, expected nodes and every selected exposed service discovered under the chosen domain; usable links/topology. |
| Embedded Grafana in Nexus | From the actual Nexus origin open Grafana in a top-level tab, complete SSO and return. Verify rendered metric series in frames, panel links, time range and refresh after polling. Check both frame policies and the deployed dashboard UID. Explain empty logs separately. |
| Home platform health history | Compare two fresh collection timestamps and increasing sample counts a minute apart in Nexus. Check a retained observation after pod replacement and advancing data after reboot. Missing or sparse intervals stay unknown. Verify this even without AI or backups. |
| Private AI scheduled Operations review | Record the prior ID. Match a new report to a successful timer activation using LastTriggerUSec and service journal times, or a scheduler-owned Job and lastScheduleTime. Verify model, source counts, current and historical evidence, matching input ID and signed-in text. Test anonymous denial, stale and missing evidence. A manual run alone cannot verify scheduling. |
| Host reboot from the client | Reopen the protected services on the intended client and refresh embedded panels. Check selected timers and fresh observations. If intervention is needed, retain failure evidence and repeat the boot test before acceptance. |
| Grafana deployed and available via Home Access SSO | Fresh shared-sign-in callback and intended application role, useful inherited home dashboard, a displayed metric panel and real signal query; no routine second application password. Preserve chosen user preferences. Native emergency login is separate. |
| Headlamp deployed and available via Home Access SSO | Actual shared-sign-in callback, intended cluster, exact human Kubernetes subject and a reversible namespace-scoped task. Deny foreign subjects/audiences and shared-service-account administration. |
| Optional AI and its selected consumer | Real user task within measured resource/latency limits, input/concurrency policy, idle cleanup or deliberate residency and reboot recovery. A short API response alone is not consumer acceptance. |
| Independent recovery | Matching datastore/token and selected application state/keys restore; restored access reaches the pinned target. Record booted-replacement verification separately from scratch integrity. |

## Shared-sign-in checks

Verify each selected client independently after Home Access is ready:

1. Follow the actual browser flow to the selected issuer and back to the exact
   registered callback over trusted HTTPS. An existing Home Access session should
   suffice unless its reauthentication policy requires another check. A second
   application-specific password is not this result.
2. Verify the resulting subject and application permissions. Deny an unapproved
   human, an agent identity where human access is required, anonymous requests and
   forged identity headers. For Headlamp, verify actual Kubernetes OIDC and the
   reversible operation; impersonated RBAC checks alone are insufficient.
3. Check account disablement, lease expiry and renewal at the consumer, including
   an already established session. State and test the maximum revocation delay:
   an offline-validated token may remain valid until expiry. Do not promise
   immediate global logout from an identity/vault database change alone.
4. Repeat discovery, token/key access, certificate trust, client-secret pickup and
   consumer access after pod replacement and host reboot. Machine protocol access
   must not widen the human account/vault allowlist. Preserve independent controller
   access and the owning backup/rollback procedure when enabling Kubernetes OIDC.
5. Protect client credentials and include matching state, keys and configuration
   in the owning recovery unit. Verify current provisioner/backup authentication
   before replacing it. Retain protected emergency administration independently
   of normal shared sign-in.

Keep graphical, HTTP/API and synthetic-console evidence separate. Use an authorized
browser on the intended client to open each route and check the result. Pause for
personal sign-in or consent when required, then resume verification directly.
If browser access is restricted, use another permitted client path that exercises
the same flow. Complete independent service checks and identify any remaining
access gap. Leave the graphical check pending until observed.

## Adapt a small site

Keep overrides in the site's inventory or play variables. Verify resolved
targets before apply. Adapt the procedure when hardware differs and record
the result and recovery steps in the site repository.

- For new clusters, set k3s_network together with cluster-cidr, service-cidr
  and cluster-dns keys. Check LAN, VPN and every node for conflicts first.
  Never renumber an enrolled cluster through bootstrap.
- For a separate data SSD, verify the approved disk and mount it persistently
  at /var/lib/rancher/k3s/storage before initial installation. Set
  k3s_storage_uuid to require the mount. Keep the same path for backup tools.
  Verify mount identity after reboot. Never mount over existing PVC data.
  Set observability_mount and observability_mount_uuid together for the
  monitoring preflight. This supplies no independent backup or restore proof.
- Use gpu_hosts as an explicit inventory target for both driver and verification
  plays, including a GPU control node when appropriate. Keep nvidia_gpu_enabled
  and discovered GPU checks. Set gpu_inference_worker to the selected node,
  verify plugin allocation and a real CUDA task there. After the pinned model
  is cached, set gpu_allow_downloads to false and check offline restart.
  Measure short and long requests, truncation, placement, latency and fidelity.
- For current telemetry without a review or backup receipt, send a synthetic trace and run
  observability-verify.yml with synthetic_trace_id set to its 32-digit hex ID. This
  checks current signals only and writes a separate receipt. Verify history,
  scheduled reviews and recovery independently. Confirm the
  relay recovers after reconnect and the latest samples advance. Historical
  lines on a graph do not establish current ingestion.
- Leave `nexus_alternate_origin` unset unless the site has a second verified
  Nexus address. Set it in inventory to an HTTPS origin such as
  `https://portal.example.test` without a trailing slash. This only displays
  a link. Verify DNS, certificate trust, SSO and anonymous denial on that address.
- Set telemetry_cluster on all hosts. Match nexus_grafana_origin to grafana_origin
  and nexus_dashboard_uid to the provisioned dashboard (default nail-soup).
  Include the exact Nexus origin in grafana_frame_origins or the SSO policy's
  frameOrigins. Without either, Grafana allows only same-origin framing.
  Preserve trusted origins on component updates. Never frame the
  identity provider. Open Grafana directly for login and return to Nexus.
- For controller-only ingress, supply nexus_restriction_middleware and
  headlamp_restriction_middleware only for existing verified Traefik source
  restrictions. Test allowed and denied clients. Set nexus_lan_dns_enabled
  or nexus_review_enabled to false only for omitted roles. These are display
  choices. They do not stop services or disable required recovery checks.
  A model server alone does not publish reports. When tailoring a local
  reviewer, separate aggregate counts from history, restrict access to the
  selected model and verify a scheduled publication before acceptance.
