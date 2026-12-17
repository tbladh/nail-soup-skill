"""Build a fixed allowlist of public source templates, never live controller files."""
import datetime as dt
import hashlib
import json
import re
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from catalog import catalog

ROOT = Path(__file__).resolve().parents[3]
FILES = {
    "apps/home-access/docs/vault.md": "Human vault operation, encrypted key custody, upgrade and recovery boundaries.",
    "apps/home-access/docs/portable-secrets.md": "Password-encrypted secret export, controller handoff and explicit migration import.",
    "apps/home-access/docs/account-management.md": "Human account administration and explicit access-lease lifecycle.",
    "bootstrap/observability/alloy-package-tasks.yml": "Shared checksum-pinned host collector installation tasks.",
    "bootstrap/observability/alloy-update.yml": "Serialized host collector updates preserving configuration and WAL.",
    "bootstrap/observability/component-update.yml": "Independent pinned updates for installed LGTM services.",
    "config/wikipedia-app.json": "Pinned independent Wikipedia application reference, endpoint and storage ownership; active content comes from application snapshot metadata.",
    "bootstrap/storage/wikipedia-volume.yml": "Isolated quota-backed, retained replaceable Wikipedia volume; dataset backups intentionally excluded.",
    "apps/home-nexus/docs/authentication.md": "Nexus OIDC login, exact-subject authorization and independent recovery.",
    "config/nexus-auth-proxy.json": "Pinned maintained OIDC gateway release and licence; no credentials.",
    "apps/home-access/docs/deployment.md": "Restricted identity enrollment, custody, backup and activation boundaries; no credentials.",
    "docs/application-standard.md": "Shared application structure, architecture, verification and release contract.",
    "apps/home-nexus/docs/architecture.md": "Nexus runtime responsibilities and application boundaries.",
    "apps/home-nexus/docs/testing.md": "Local synthetic checks versus explicit live acceptance.",
    "apps/home-nexus/deploy/tasks.yml": "Application-owned deployment sequence; waits for readiness before routing traffic.",
    "bootstrap/web/web-isolation-verify.py": "Checks boundaries and optionally exercises independent rolling redeployments.",
    "bootstrap/web/web-isolation-verify.yml": "Operator-invoked deployment isolation verification.",

    "apps/home-nexus/deploy/workload.yaml.j2": "Dedicated Nexus deployment; independent from certificate downloads.",
    "apps/home-nexus/deploy/web.yaml.j2": "Nexus-only browser assets and nginx configuration.",
    "apps/home-nexus/deploy/service.yaml": "Nexus Service selector owned by the application.",
    "apps/home-nexus/web/nginx.conf": "Nexus frontend and fixed loopback API routes only.",
    "bootstrap/web/ca-downloads.yml": "Independent public certificate download deployment entry point.",
    "bootstrap/web/ca-downloads.yaml.j2": "Certificate-only nginx workload with no Kubernetes reader identity.",

    "apps/home-nexus/src/observability.py": "Algorithmic health-history projection with unknown gaps and no model input.",
    "apps/home-nexus/src/service_errors.py": "Classified container/journal log counts and failed service/pod aggregates; no raw messages.",
    "apps/home-nexus/src/review_health.py": "Deterministic review failure, stale publication and overdue attempt markers.",
    "bootstrap/nexus/nexus-review-update.yml": "Update the installed reviewer without credential or schedule changes.",
    "bootstrap/ai/ai-gateway-routing.yml": "Reconcile gateway routing and public tokenizer artifacts without changing credentials.",
    "bootstrap/ai/ai-tokenizers.tasks.yml": "Checksum-verified pinned public tokenizer cache for offline counting.",
    "bootstrap/observability/observability-access.yml": "Recoverable native Grafana access prepared before publishing the route.",
    "bootstrap/observability/observability-access.py": "Windows Credential Manager access helper; never embeds passwords in the portal.",
    "bootstrap/observability/observability-secrets.py": "Create missing Grafana credentials without rotation or display.",
    "bootstrap/observability/grafana-bootstrap.py": "Verify anonymous denial and operator Editor writes before LAN publication.",
    "bootstrap/observability/grafana-sso.md": "Home Access sign-in, explicit Grafana roles, session limits and recovery.",
    "bootstrap/home-access/service-sso.md": "Service sign-in choices, first-login guidance and useful shared starting views.",
    "bootstrap/observability/grafana_defaults.py": "Establish an organization home dashboard while preserving chosen preferences.",
    "bootstrap/observability/grafana-sso.yml": "Back up identity and Grafana, prepare the client and reconcile only Grafana.",
    "bootstrap/observability/grafana_sso.py": "Validated human admission, issuer trust, client delivery and scoped egress.",
    "bootstrap/observability/grafana-client.py": "Preserve the exact confidential-client registration and protected delivery credential.",
    "bootstrap/observability/grafana-sso-check.py": "Check native recovery and credential pickup; revoke changed Grafana admissions.",
    "bootstrap/observability/grafana-publish-tasks.yml": "Shared Grafana route and operator source restrictions.",
    "bootstrap/observability/grafana-publish.yml": "Publish Grafana only after authentication and Editor write checks pass.",
    "bootstrap/observability/observability-verify.py": "Checks real node log/metric delivery, provisioned Grafana and a reviewer trace.",
    "bootstrap/observability/observability-verify.yml": "Repeatable private telemetry acceptance through the authorized controller.",
    "docs/observability.md": "LGTM, logging, retained review evidence, private access, backup and recovery ownership.",
    "docs/application-observability.md": "Cross-repository logging, metrics and tracing integration and acceptance contract.",
    "config/observability-targets.json": "Explicitly approved application metric scrape endpoints; no credentials.",
    "apps/home-nexus/src/review.py": "Retained projected history, hourly packet generation and scoped overview review.",
    "apps/home-nexus/src/review_prompt.txt": "Fixed overview reviewer instructions; collected observations remain untrusted data.",
    "apps/home-nexus/src/access_observer.py": "Public SSH key fingerprints and access configuration digests only.",
    "bootstrap/nexus/nexus-review.yml": "Persistent journals, metadata-only auditing, collection and hourly review services.",
    "bootstrap/nexus/nexus-review-bootstrap.py": "Reconciles a scoped inference credential without displaying values.",
    "bootstrap/observability/observability.yml": "Pinned internal LGTM deployment and host collector lifecycle.",
    "bootstrap/observability/observability-build.py": "Internal single-node LGTM resources, limits and provisioned dashboard.",
    "bootstrap/observability/alloy.config.j2": "Local journal/container log collection, redaction and metric forwarding.",
    "bootstrap/observability/telemetry-relay.py": "Source-restricted, write-only LAN ingestion relay for enrolled nodes.",
    "bootstrap/observability/observability-backup.yml": "Encrypted telemetry backup schedule and review activation gate.",
    "bootstrap/observability/observability-backup.py": "Consistent SQLite and quiesced telemetry snapshots with scratch verification.",
    "config/observability.json": "Official LGTM version and image digest pins.",
    "docs/security-maintenance.md": "Layered maintenance, verified recovery snapshots, guarded routing and evidence-based task closure.",
    "bootstrap/fleet/management-route.yml": "Guarded wired-route preference with verified alternate pinned SSH and timed rollback.",
    "apps/home-nexus/src/go_buildinfo.py": "Read-only extraction of Go toolchain and linked module facts from the actual running Traefik executable.",
    "bootstrap/fleet/security-packages.yml": "Apply exact backend-observed APT security candidates without package removals.",
    "bootstrap/fleet/maintenance-reboot.yml": "Serialized pinned-SSH reboot, kernel and node readiness checks.",
    "bootstrap/fleet/maintenance-snapshot.py": "Encrypted pre-upgrade datastore/token backup and isolated scratch restore verification.",
    "bootstrap/k3s/k3s-upgrade.yml": "Server-first, one-minor-at-a-time K3s upgrades after verified rollback snapshots.",
    "bootstrap/k3s/k3s-upgrade-node.yml": "Verified binary replacement and explicit version/readiness gates.",
    "bootstrap/fleet/platform-security.yml": "Persistent image overrides for Traefik and the local-path controller without replacing claims.",
    "config/k3s-releases.json": "Pinned default/intermediate K3s versions with upstream artifact hashes.",
    "config/platform-security.json": "Immutable platform controller image references maintained by the security playbook.",
    "bootstrap/nexus/nexus-ui.yml": "Focused update of nexus code and shared web assets, preserving credentials and host services.",
    "apps/home-nexus/src/worklist.py": "Algorithmic task creation and verified closure, with separate controller-authored workflow activity.",
    "docs/security-worklist.md": "Provenance, agent work-item commands and backend closure checks.",
    "docs/nexus-ux-and-reliability.md": "Dashboard research, information hierarchy and reliability acceptance priorities.",
    "apps/home-nexus/src/dns_probe.py": "Bounded UDP/TCP resolver observations and expected-answer checks.",
    "apps/home-nexus/src/dns-host-status.py": "Credential-free status for the standalone DNS host; restricted to the control plane.",
    "bootstrap/dns/pi-dns-status.yml": "Non-root status service with source-IP restrictions; no cluster credentials.",
    "config/dns-resolvers.json": "Explicit standalone infrastructure resolver endpoints; no secrets.",
    "bootstrap/dns/pi-dns-handoff.py": "Verified host-key rotation with a held authenticated recovery session.",
    "bootstrap/dns/pi-dns-retire-seed.py": "Remove retired bootstrap identity copies while preserving Wi-Fi and instance state.",
    "bootstrap/dns/pi-dns-prepare.py": "Private Wi-Fi prompt and pinned SSH seed preparation; no secret values in source.",
    "bootstrap/dns/pi-dns-image.py": "Signed Ubuntu image verification and offline cloud-init customization.",
    "bootstrap/dns/pi-dns-flash.ps1": "Explicit removable-card identity guard and verified Windows write.",
    "docs/pi-backup-dns.md": "Headless Pi enrollment, bootstrap key rotation and independent DNS operation.",
    "apps/home-nexus/src/freshness.py": "Release/advisory assessment and terse agent review input; no inference or upgrades.",
    "apps/home-nexus/src/security-host.py": "Read-only local APT security evidence with package-list timestamps.",
    "apps/home-nexus/src/security-relay.py": "Sanitized node reports relayed to one dedicated ConfigMap.",
    "apps/home-nexus/deploy/nexus-security.yaml.j2": "Sanitized report relay with narrow namespaced permissions.",
    "bootstrap/nexus/nexus-security.yml": "Hourly read-only host security observations on enrolled nodes.",
    "bootstrap/ai/gpu-inference.yml": "GPU-worker preflight and warm model deployment ownership.",
    "bootstrap/ai/gpu-inference.yaml.j2": "Preemptible model server, cache, residency probes and internal-only service.",
    "bootstrap/ai/gpu-inference-start.sh": "Digest verification and one-time model preload; no periodic generation.",
    "docs/gpu-inference.md": "Model research, measured acceptance, priority semantics and WebUI capabilities.",
    "bootstrap/ai/ai-gateway.yml": "Shared LAN AI platform deployment and separated credential injection.",
    "bootstrap/ai/ai-gateway.yaml.j2": "Pinned AI services, storage, ingress and network policy templates.",
    "bootstrap/ai/ai-gateway-config.yaml.j2": "Explicit local model registration; no automatic cloud fallback.",
    "bootstrap/ai/ai-container.apparmor": "Scoped container profile retaining default filesystem restrictions.",
    "bootstrap/ai/ai-backup.yml": "Consistent snapshot integration with the existing encrypted backup service.",
    "bootstrap/ai/ai-snapshot.py": "Validated PostgreSQL and SQLite snapshot implementation.",
    "docs/ai-gateway.md": "AI endpoints, access ownership, verification, maintenance and recovery.",
    "bootstrap/gpu/gpu-host.yml": "Signed NVIDIA compute driver and pinned container toolkit installation.",
    "bootstrap/gpu/gpu-plugin.yaml": "Digest-pinned Kubernetes NVIDIA device plugin on verified workers.",
    "bootstrap/gpu/gpu-cuda-test.yaml": "Disposable CUDA benchmark requesting a real schedulable GPU.",
    "bootstrap/gpu/gpu-verify.yml": "Host, runtime, device plugin and CUDA acceptance checks.",
    "docs/gpu.md": "GPU workload requests, maintenance, recovery and verification.",
    "bootstrap/k3s/k3s.yml": "Install the control plane and workers; retain explicit roles.",
    "bootstrap/k3s/k3s-install.yml": "Pinned K3s artifact installation and service configuration.",
    "bootstrap/dns/lan-dns.yml": "Host DNS service, forwarding, sandboxing and LAN access rules.",
    "bootstrap/web/apps-ingress.yml": "Wildcard TLS, service routes and dashboard authentication references.",
    "bootstrap/web/site-trust.yml": "Public CA downloads and shared web deployment automation.",
    "bootstrap/web/site-trust.yaml.j2": "Shared ingress routes and authentication middleware.",
    "bootstrap/headlamp/headlamp.yaml.j2": "Native OIDC dashboard, exact-subject administration and restricted service account.",
    "bootstrap/headlamp/headlamp.yml": "Independent Headlamp deployment and authorization verification.",
    "bootstrap/headlamp/headlamp-backend-check.py": "Ephemeral management probe for anonymous and forged-header denial before route publication.",
    "bootstrap/headlamp/headlamp-api-oidc.yml": "Additive issuer/audience/subject trust with independent controller recovery.",
    "docs/headlamp.md": "Headlamp identity, Kubernetes permission boundaries and recovery recipe.",
    "bootstrap/web/site-web.conf": "Certificate-download nginx server only.",
    "bootstrap/nexus/nexus.yml": "Host observer and nexus status service deployment.",
    "apps/home-nexus/deploy/nexus.yaml.j2": "Precisely scoped reader permissions and code ConfigMap.",
    "bootstrap/fleet/automation.yml": "Dedicated host-administration account enrollment.",
    "bootstrap/storage/backup.yml": "USB mount and encrypted nightly backup setup.",
    "bootstrap/storage/backup-k3s.sh": "Consistent datastore backup and application-volume registrations.",
    "bootstrap/storage/usb-volume.yml": "Node-local bulk volume and filesystem quota integration.",
    "bootstrap/web/make-site-ca.py": "Certificate issuance under the existing root; contains no private keys.",
    "bootstrap/controller/controller_secrets.py": "Platform credential-store adapter; contains no credentials.",
    "apps/home-nexus/src/server.py": "Read-only projection and freshness logic used by this interface.",
    "apps/home-nexus/src/service_domains.py": "Validated site-owned discovery zones and application-domain defaults.",
    "apps/home-nexus/deploy/service-domain-tasks.yml": "Derive and validate discovery domains before preview or deployment.",
    "apps/home-nexus/src/host-observer.py": "Allowlisted host health observations; no arbitrary command endpoint.",
    "apps/home-nexus/src/catalog.py": "Curated technology explanations, official links and planned capabilities.",
    "apps/home-nexus/tools/build-content.py": "The fixed source allowlist used by this explorer.",
    "apps/home-nexus/web/status.js": "Browser navigation, live state, filtering and safe text rendering.",
    "apps/home-nexus/web/home.html": "The nexus shell and its four views.",
    "apps/home-nexus/web/home.css": "Responsive presentation and navigation layout.",
    "AGENTS.md": "Ownership, secret handling and living-documentation obligations.",
    "DEPLOYMENT.md": "Cross-repository application deployment workflow.",
    "docs/lan-dns.md": "DNS, wildcard HTTPS, verification, limitations and rollback.",
    "docs/operations.md": "Operations, backups and independent controller recovery.",
    "docs/nexus.md": "Live-documentation ownership, observation sources, permissions and recovery.",
}


def build():
    files = []
    for name, description in FILES.items():
        normalized = name.replace('\\', '/')
        if normalized.startswith('/') or ':' in normalized or any(part.startswith('.') for part in normalized.split('/')):
            raise ValueError("Local/hidden operational material cannot be published")
        path = ROOT / name
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError("Source allowlist may not escape the repository")
        if any(part.startswith('.') for part in path.resolve().relative_to(ROOT).parts):
            raise ValueError("Resolved source may not include local operational material")
        text = path.read_text(encoding="utf-8")
        if re.search(r"-----BEGIN (?:OPENSSH |RSA |EC |ENCRYPTED )?PRIVATE KEY-----", text):
            raise ValueError("Private key material in a published source file")
        files.append({"path": name, "description": description, "content": text,
                      "sha256": hashlib.sha256(text.encode()).hexdigest(), "kind": "Repository source template"})
    digest = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
    return {"server.py": (ROOT / "apps/home-nexus/src/server.py").read_text(encoding="utf-8"),
            "service_domains.py": (ROOT / "apps/home-nexus/src/service_domains.py").read_text(encoding="utf-8"),
            "review_health.py": (ROOT / "apps/home-nexus/src/review_health.py").read_text(encoding="utf-8"),
            "dns-resolvers.json": (ROOT / "config/dns-resolvers.json").read_text(encoding="utf-8"),
            "freshness.py": (ROOT / "apps/home-nexus/src/freshness.py").read_text(encoding="utf-8"),
            "worklist.py": (ROOT / "apps/home-nexus/src/worklist.py").read_text(encoding="utf-8"),
            "catalog.json": json.dumps(catalog()),
            "configs.json": json.dumps({"builtAt": dt.datetime.now(dt.timezone.utc).isoformat(), "sourceDigest": digest, "files": files})}


if __name__ == "__main__":
    print(json.dumps(build()))
