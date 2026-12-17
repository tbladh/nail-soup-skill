# Shared AI services

Own the gateway, credentials and persistent model runtime integration. The GPU host inference workload uses optional spare GPU capacity; see docs/gpu-inference.md.

For Windows/WSL credential installation, the access helper
requires `--controller-credentials` with the selected absolute WSL file path;
`--distribution` selects the installed WSL distribution. It reads through a direct
`cat -- PATH` invocation, not a shell-expanded checkout name. Keep the stream private.

Follow [the owning runbook](../../docs/ai-gateway.md) for prerequisites, inputs, retry
behaviour, verification and recovery. Commands run from the repository root; choose
the intended inventory explicitly. [Bootstrap index](../README.md).

## Maintained files

- [ai-access.py](ai-access.py)
- [ai-backup.yml](ai-backup.yml)
- [ai-bootstrap.py](ai-bootstrap.py)
- [ai-container.apparmor](ai-container.apparmor)
- [ai-gateway-config.yaml.j2](ai-gateway-config.yaml.j2)
- [ai-gateway-routing.yml](ai-gateway-routing.yml)
- [ai-gateway.yaml.j2](ai-gateway.yaml.j2)
- [ai-gateway.yml](ai-gateway.yml)
- [ai-secrets.py](ai-secrets.py)
- [ai-snapshot.py](ai-snapshot.py)
- [ai-tokenizers.tasks.yml](ai-tokenizers.tasks.yml)
- [ai-verify.py](ai-verify.py)
- [gpu-inference-preemption-check.yml](gpu-inference-preemption-check.yml)
- [gpu-inference-start.sh](gpu-inference-start.sh)
- [gpu-inference-verify.py](gpu-inference-verify.py)
- [gpu-inference.yaml.j2](gpu-inference.yaml.j2)
- [gpu-inference.yml](gpu-inference.yml)

## CPU-only inference

`cpu-inference.py` renders a separate, bounded Ollama service on one explicitly
selected node. No GPU device/plugin is required or requested. Use it for small
quantized models when private inference is selected and the node has capacity.
It does not deploy the full gateway, a chat UI or the Nexus review/tokenizer path.
Those are separate consumers to wire and verify; successful inference alone is
not a completed operator-facing AI feature or evidence of useful security advice.

The operator repository owns the profile JSON. Supply exactly these fields:
`schema` (1), `node`, immutable `image` (`registry/image@sha256:<64 hex>`), explicit
`model` tag, full `modelDigest` (64 hex from the selected model manifest),
`memoryMiB`, `cpuMillis`, `context`, `storageGiB`, and `clients` (list of
`{"namespace":"selected-namespace","app":"selected-client-label"}`). Resolve
actual artifacts and licenses before pinning them; never invent digest values.
A small Q4 model can be evaluated with 2048 MiB, 1000 CPU millis, context 1024,
4 GiB model storage and one concurrent request. These are starting budgets, not
measured capacity guarantees. Leave control-plane, identity and backup headroom.

From the verified controller, render, inspect and server-dry-run before applying:

```sh
python3 bootstrap/ai/cpu-inference.py render --config inventory/cpu-inference.json > .local/cpu-inference.json
kubectl apply --server-side --field-manager=nail-soup-cpu-inference --dry-run=server -f .local/cpu-inference.json
kubectl apply --server-side --field-manager=nail-soup-cpu-inference -f .local/cpu-inference.json
kubectl -n home-ai rollout status deployment/cpu-inference
kubectl -n home-ai port-forward --address 127.0.0.1 service/cpu-inference 11434:11434
```

In a second protected controller terminal, `prepare` explicitly downloads the
chosen model if absent, checks its digest, then runs first/warm inference. `verify`
does not download. A mismatching installed model is rejected before inference;
a changed upstream tag is not accepted as the pinned model.

```sh
python3 bootstrap/ai/cpu-inference.py prepare --config inventory/cpu-inference.json --endpoint http://127.0.0.1:11434
python3 bootstrap/ai/cpu-inference.py verify --config inventory/cpu-inference.json --endpoint http://127.0.0.1:11434
```

The management API remains ClusterIP-only, with an explicit namespace AND pod-label
consumer policy. DNS and public HTTPS download egress are allowed; private-address
egress is excluded. Confirm cluster DNS labels and actual policy enforcement,
including denied callers. This API has model-management authority: do not expose
it through unauthenticated ingress or a broad host port. Stop the forward with
Ctrl+C. Consumer labels are not application authentication across trust boundaries.

Verify real pod/process memory, CPU throttling, restarts, model digest, reported
zero GPU allocation, latency and the selected consumer after rollout and reboot.
The tool reports model allocation and timings, not resident memory or answer
quality. Model files are replaceable downloads when pins remain available; keep
profile/pins in the operator repository and decide cache backup separately.
Reapplying the same profile or preparing the same digest is safe to retry; it never
deletes a PVC/model or rotates credentials. Preserve data before retirement.
Runtime failure must not block identity, backups or deterministic Nexus.

## Windows credential custody

The access helper uses the shared `bootstrap/controller/service_access.py` module.
Select one credential, site, HTTPS origin and account per operation. The site and
origin identify its Windows Credential Manager entry. Import refuses replacement
unless `--replace` is supplied.

Run from the operator repository in Windows Python. For example, replace the site,
origin, account and protected WSL file path below with the selected installation.

```powershell
python bootstrap/ai/ai-access.py --site birch --origin https://llm.apps.birch.test --account coding-client --credential coding --install-from-controller --controller-credentials /protected/service-credentials.json
python bootstrap/ai/ai-access.py --site birch --origin https://llm.apps.birch.test --account coding-client --credential coding --verify --ca-file C:/protected/site-root-ca.crt
```

Verification uses trusted HTTPS and refuses redirects. It checks Grafana account
identity, Open WebUI sign-in, or an authenticated coding model catalogue. It does
not generate inference requests. Gateway administration uses manual reveal because
this helper does not implement its browser session protocol. Use `--show` to open a
masked local dialog with deliberate reveal and automatic closure after one minute.
Never collect screenshots or record this dialog. Secrets are not written to stdout,
the clipboard or error messages. System TLS trust may be used instead of `--ca-file`.
Importing an entry associates it with the supplied origin; verify that origin first.

## Site domains

Set `apps_domain` in `config/ai-gateway.json` to the same application domain used
for DNS and TLS. Gateway and chat routes, advertised origins and the bootstrap and
verification clients derive their URLs from it. The default is `apps.home.arpa`.
Import Windows credentials with the resulting HTTPS origin. Changing a domain
requires matching DNS, TLS and client configuration before verification.

Copy the AI gateway example from the recipe configuration and supply selected
backend registrations and network ranges before running deployment. The empty
example describes an unconfigured optional gateway.
