# Profiles and site inputs

Select components according to their prerequisites and deploy them through their
component runbooks. The smallest starting point is one always-on x64 server plus
an independent controller and recovery storage. Workers, GPU, Pi and NAS are optional.

| Profile | Contents | Prerequisites and acceptance |
| --- | --- | --- |
| Base | Ubuntu provisioning, pinned host enrollment, K3s, DNS, storage, external administration and recovery | Designated hardware/disks, non-overlapping ranges, independent controller and tested restore |
| Operational core | Home Access identity/vault, Home Nexus with retained health history, Grafana and Headlamp, LAN names, ingress and trust | Explicit origins and administrator subject, persistent identity data, independent recovery; Nexus, Grafana and Headlamp verified individually through Home Access SSO |
| Observability | Shared logs, metrics, traces and Grafana data sources | Include the subset required by selected applications; extended retention and additional coverage are choices. Verify actual application telemetry arrival and queries through the signed-in Grafana account. |
| AI | Private inference for a real task and scheduled, evidence-linked Operations reviews in Nexus | Chosen models/runtime, memory/context/concurrency limits and measured latency; no silent cloud fallback |
| GPU acceleration | Capability-selected NVIDIA drivers, container toolkit and device plugin | Supported hardware/driver/image combination and actual resource test; skip on CPU-only or incompatible hosts |
| Backup DNS | Standalone secondary resolver | Separate host, network and trust enrollment; never implicitly join it to K3s |

The base plus operational core is the recommended Nail Soup starting point.
Agree a smaller scope explicitly when appropriate; Headlamp is not silently
omitted and native Grafana access does not complete an SSO requirement. Verify
that the selected integrations have deployable owners before promising the result.
Add other profiles according to operator needs. Select model catalogues and product
applications explicitly. See [service choices](services.md) for additional applications.

Home Access general release requires its gates, including retained logs, actual
application metrics/traces, Grafana integration and independent recovery. Include
the required local observability components and their resource budgets when
choosing the operational core for general use. Extra retention and monitoring coverage can be
deferred; required identity acceptance cannot be dropped to make a smaller profile
appear complete. Review [the activation procedure](../recipe/apps/home-access/docs/deployment.md)
before presenting the operator's installation plan.

An explicitly isolated synthetic qualification uses the application's controlled
integration procedure with its operator/client restrictions retained. Successful
test activation does not satisfy missing production gates or authorize real-data
migration and broader access.

## Adapt to capabilities

For each selected feature record the chosen implementation, whether an existing
recipe covers it, required adaptation, acceptance checks and the reduced capability
when it is deferred. Do not equate an attractive fallback with an installed adapter.

| Missing or constrained capability | Practical choice | What must remain explicit |
| --- | --- | --- |
| Desktop credential store on a headless Linux controller | Use encrypted keys and protected interactive bootstrap, with independently retained password-encrypted recovery records; prepare a tested service adapter for unattended jobs. | No assumed desktop/automatic keyring unlock, plaintext fallback or second editable vault. Verify the actual consumers and recovery without the old host key; see [credential custody](credentials.md). |
| Dedicated GPU | Keep core services CPU-only. Defer AI, evaluate a small quantized CPU model, or register an available model server on another host. | GPU-specific manifests stay disabled. A CPU-compatible image/startup configuration, measured RAM/latency and concurrency limits are required; removing a GPU request is insufficient. |
| Supported NVIDIA device | Assess a supported integrated/alternative GPU or CPU backend on its own merits. | NVIDIA drivers/device plugins are not a generic accelerator abstraction. Verify architecture, runtime API and real inference before advertising a route. |
| Local inference capacity | Keep deterministic Nexus health/discovery and use human review. An explicitly selected external model endpoint is another option. | Mark inference-based review unavailable when absent. External endpoints need an operator decision about data sent, credentials, cost, network failure and capability support. |
| Multiple servers | Co-locate core services on the single always-on server with resource reservations; add workers later. | Shared failure domain and maintenance downtime remain. A sleeping laptop is optional capacity, not an assumed control plane. |
| RAM/CPU budget | Limit batch jobs, model context/concurrency and retention; defer heavy services or use existing collectors elsewhere. | Do not reduce identity/recovery guarantees. Telemetry not collected stays unassessed; a successful health request is not full observability. |
| Dedicated secondary DNS host | Use the operator's existing independent resolver if appropriate, or omit secondary DNS. Stage controller-local name resolution while LAN DNS is prepared. | Controller-only entries do not provide household-wide DNS. A resolver inside the same cluster is not an independent outage fallback; test before router adoption. |
| Separate USB backup drive | Select an existing NAS or remote encrypted destination through the owning backup implementation. | Verify mount/credentials, adapter support, encryption and independent restore. Same-disk copies do not satisfy recovery; stop readiness acceptance if no independent backup exists. |
| Large dataset disk | Choose smaller/language-specific/text-focused Kiwix libraries, fewer media originals or delayed indexing. | Budget staging plus published data, growth and backup. A ZIM can be redownloaded only if its version/source/integrity and recovery policy permit it. |
| Matching CPU architecture | Use architecture-specific media and verified multi-architecture images; expand only after compatibility review. | Initial control-plane path is x64. ARM workers need their own media and image checks; do not assume x64-only apps or CUDA images will run. |

Keep workloads off nodes that cannot satisfy their availability, architecture,
memory, storage or device requirements. Optional services can remain disabled while
the core operates. If an alternative needs new manifests, an adapter or image work,
implement and test that integration as a separate scoped change before deployment.

Resolve these inputs through existing records and discovery as their deployment
stages approach. First propose a useful starting outcome from available facts.
Ask for a missing input only when the current decision or action depends on it:

- Site identifier, new/existing status, controller platform and protected state paths.
- Approved hardware, architecture, wipe targets, storage and always-on control plane.
- LAN and VPN ranges, pod/service CIDRs, reservations, resolver ownership and names.
- Chosen domain/origins, ingress, CA/trust distribution and renewal owner.
- Explicit administrator identity, allowed subjects and identity recovery route.
- Backup device/store, retention, recovery owners and selected application data.
- Selected optional profiles and measured hardware capabilities.

Use stated application goals and constraints. Resolve a missing preference such
as data residency only when it materially affects the design. Prefer a feasible small
deployment that can grow over exhausting capacity with every optional profile.

Keep a site-owned choices document and identify the script or configuration field
that consumes each input. Use synthetic values in shared examples. Password login
must suffice for Home Access; passkeys are optional.
Never bootstrap administrative privilege from whoever reaches a public page first.

## Names and coexistence

Recommend `apps.home.arpa` for a new home installation, giving routes such as
`home.apps.home.arpa`, `auth.apps.home.arpa`, `grafana.apps.home.arpa` and
`headlamp.apps.home.arpa`. Confirm DNS ownership and collisions before adopting
those names. [RFC 8375](https://www.rfc-editor.org/rfc/rfc8375.html) reserves
`home.arpa` for local naming in residential networks; it does not identify a
particular operator or grant trust to a service.

Use a `.test` domain only when the operator explicitly selects a test namespace or
an isolated environment supplies that domain as an input.
[RFC 2606](https://www.rfc-editor.org/rfc/rfc2606.html) reserves `.test` for testing.
VM detection, physical hardware and the mere presence of another cluster do not
automatically select that suffix. Do not copy a fixture's DNS rule, addresses,
gateway or wildcard into an unrelated installation.

If another installation already owns the proposed names, recommend a separate
agreed zone (for example `apps.trial.home.arpa`) and independent site state. Keep
the existing cluster's DNS, CA, inventory, credentials and router configuration
unchanged. Inspect stale hosts-file, VPN and controller DNS overrides before
testing; a reused name may still point at an earlier installation. Different names
do not establish network isolation: resolve the address/routing and trust boundary
separately. Do not silently adopt a discovered cluster.

Pass the chosen application domain consistently to repository initialization,
media/network configuration where applicable, DNS, certificates, every app/client
origin, callbacks, discovery filters, probes and links. Verify all selected service
routes appear in Nexus under that domain. A successful node query with an empty
service inventory is not complete discovery. Test actual name resolution from the
operator and application clients before changing household DNS adoption.
