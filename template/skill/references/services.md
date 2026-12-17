# Optional household services

Use this reference when the operator wants useful applications beyond the platform
core. Propose a small selection around their needs and hardware; do not install the
catalogue automatically. These are service choices, not bundled turnkey deployments.
Review current upstream requirements and a pinned release before implementation.

| Service | Why add it? | Modest deployment and important dependencies |
| --- | --- | --- |
| [Kiwix Server](https://get.kiwix.org/en/solutions/applications/kiwix-server/) | Read Wikipedia and other ZIM reference libraries over the LAN when internet access is unavailable. | No inference/GPU dependency. Select languages and smaller/text-focused editions first; budget download staging, search memory and published dataset storage. Verify dataset integrity before promotion. |
| [Paperless-ngx](https://docs.paperless-ngx.com/setup/) | Store, OCR and search household documents. | Use the appropriate OCR languages and bounded ingestion workers. Protect originals, database and access; test document restoration. CPU/storage pressure during bulk import matters more than a dedicated GPU. |
| [Immich](https://docs.immich.app/install/requirements/) | Manage a household photo/video library. | Budget originals, database, thumbnails and background work. On constrained systems reduce/disable machine-learning features; a media library is not its own independent backup. [ML acceleration is optional](https://docs.immich.app/features/ml-hardware-acceleration/). |
| [Jellyfin](https://jellyfin.org/docs/general/administration/hardware-selection/) | Share household media with compatible clients. | Prefer direct playback on modest hardware. Heavy transcoding can overwhelm a CPU; assess supported integrated graphics/accelerators and actual client formats before promising concurrent streams. |
| [Home Assistant](https://www.home-assistant.io/installation) | Home automation and local device integration. | Compare the recommended dedicated OS/VM path with Container's capabilities. Radios, USB/network discovery, updates and outage behaviour need explicit ownership; running it inside Kubernetes is a separate integration decision. |

For offline knowledge, start with Kiwix's browser/search experience. An AI answer
layer can be considered later, with verified model capacity, source citations and
data-use rules; an LLM is not needed to make the reference library useful.

## Kiwix integration boundary

The recipe includes an optional external-application configuration hook at
`recipe/config/wikipedia-app.json` and storage integration under `recipe/bootstrap/storage/`.
For a selected deployment, resolve the independent application repository and
pinned release, derive the endpoint and namespace from site configuration, and
apply the agreed dataset recovery policy before enabling the hook.
Do not infer that Kiwix source, a chosen ZIM library or a complete application
deployment is included merely because this hook exists.

Prefer the operator's selected topics/languages to an unnecessarily large dataset.
Record upstream version/source and integrity evidence. Keep a working published
library while an update downloads and verifies; account for temporary disk use.
Decide whether datasets are backed up or reproducibly redownloaded, and verify
metadata/configuration recovery either way. Offline reading after download does
not establish an air-gapped cluster-bootstrap path.

## Integrate one application at a time

1. Agree the use case, access policy, storage/data ownership, expected load and
   fallback. Check architecture support and available capacity before choosing images.
2. Select a pinned application release in its owning repository. Follow
   [deployment handoff](../recipe/DEPLOYMENT.md); do not copy product source into the
   shared platform recipe or invent a second deployment owner.
3. Configure DNS/HTTPS, persistent volumes, narrowly scoped credentials and resource
   limits. Verify the app's supported authentication/client flows; do not assume it
   natively supports Home Access OIDC or that a web proxy will suit every client.
4. Configure protected logs/metrics/traces under the
   [observability contract](../recipe/docs/application-observability.md), and verify
   actual arrival. Add service links, discovery, topology and recovery notes to Nexus.
5. Test application behaviour, unauthorized access denial, independent restart and
   data restore before adopting it. Keep independent backup copies of irreplaceable
   originals; recoverable public datasets can use an explicitly verified different
   retention policy. Record resource/performance limits instead of inferring capacity.

Keep optional application failure from taking down the control plane, Home Access,
DNS or recovery. New storage/runtime/device adapters require their own verified
implementation; a service proposal is not evidence that such wiring exists.
