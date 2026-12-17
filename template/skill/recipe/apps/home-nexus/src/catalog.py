"""Technology definitions with optional operator-owned site explanations."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TECHNOLOGIES = [
    ('kiwix', 'Kiwix / Offline reference', 'Applications', 'Serves compressed offline encyclopedia snapshots with included images and full-text search.', 'Serves compressed offline encyclopedia snapshots with included images and full-text search.', 'https://kiwix.org/', 'Kiwix', 'config/wikipedia-app.json'),
    ('oauth2-proxy', 'OAuth2 Proxy', 'Access', 'An OIDC-aware reverse proxy that requires a signed login session.', 'An OIDC-aware reverse proxy that requires a signed login session.', 'https://oauth2-proxy.github.io/oauth2-proxy/', 'OpenID_Connect', 'apps/home-nexus/docs/authentication.md'),
    ('home-access', 'Home Access', 'Access', 'Provides password identity, account leases, human vault storage and standards-based single sign-on.', 'Provides password identity, account leases, human vault storage and standards-based single sign-on.', 'https://documentation.openiddict.com/', 'OpenID_Connect', 'apps/home-access/docs/deployment.md'),
    ('loki', 'Grafana Loki', 'Observability', 'Stores and queries labelled logs.', 'Stores and queries labelled logs.', 'https://grafana.com/docs/loki/', 'Grafana', 'docs/observability.md'),
    ('grafana', 'Grafana', 'Observability', 'Queries metrics, logs and traces through provisioned dashboards.', 'Queries metrics, logs and traces through provisioned dashboards.', 'https://grafana.com/docs/grafana/', 'Grafana', 'bootstrap/observability/observability-build.py'),
    ('tempo', 'Grafana Tempo', 'Observability', 'Stores distributed traces received through OpenTelemetry.', 'Stores distributed traces received through OpenTelemetry.', 'https://grafana.com/docs/tempo/', 'Distributed_tracing', 'docs/application-observability.md'),
    ('mimir', 'Grafana Mimir', 'Observability', 'Stores Prometheus-compatible historical metrics.', 'Stores Prometheus-compatible historical metrics.', 'https://grafana.com/docs/mimir/', 'Time_series_database', 'config/observability-targets.json'),
    ('alloy', 'Grafana Alloy', 'Observability', 'Collects and forwards logs and metrics.', 'Collects and forwards logs and metrics.', 'https://grafana.com/docs/alloy/', 'Observability_(software)', 'bootstrap/observability/alloy.config.j2'),
    ('review', 'Operations reviewer', 'Observability', 'Turns retained backend observations into a short agent-authored explanation.', 'Turns retained backend observations into a short agent-authored explanation.', 'https://opentelemetry.io/', 'Observability_(software)', 'apps/home-nexus/src/review_prompt.txt'),
    ('litellm', 'LiteLLM', 'AI services', 'A model API gateway with authentication and explicit routing.', 'A model API gateway with authentication and explicit routing.', 'https://docs.litellm.ai/', 'API_management', 'docs/ai-gateway.md'),
    ('openwebui', 'Open WebUI', 'AI services', 'A browser interface for conversations with language models.', 'A browser interface for conversations with language models.', 'https://docs.openwebui.com/', 'Large_language_model', 'bootstrap/ai/ai-gateway.yaml.j2'),
    ('ollama', 'Ollama', 'AI services', 'A server for running and exposing language models.', 'A server for running and exposing language models.', 'https://docs.ollama.com/', 'Large_language_model', 'docs/gpu-inference.md'),
    ('postgres', 'PostgreSQL', 'AI services', 'A relational database with transactional storage.', 'A relational database with transactional storage.', 'https://www.postgresql.org/', 'PostgreSQL', 'bootstrap/ai/ai-backup.yml'),
    ('ubuntu', 'Ubuntu Server', 'Hosts', 'A Linux operating system for servers.', 'A Linux operating system for servers.', 'https://ubuntu.com/server', 'Ubuntu', 'bootstrap/k3s/k3s.yml'),
    ('linux', 'Linux', 'Hosts', 'The kernel that manages processes, memory, networking and devices.', 'The kernel that manages processes, memory, networking and devices.', 'https://kernel.org/', 'Linux', 'bootstrap/k3s/k3s.yml'),
    ('systemd', 'systemd', 'Hosts', 'The service manager that starts processes and schedules timer jobs.', 'The service manager that starts processes and schedules timer jobs.', 'https://systemd.io/', 'Systemd', 'bootstrap/dns/lan-dns.yml'),
    ('dhcp', 'DHCP', 'Network', 'DHCP distributes network addresses, gateways and DNS settings.', 'DHCP distributes network addresses, gateways and DNS settings.', 'https://www.rfc-editor.org/rfc/rfc2131', 'Dynamic_Host_Configuration_Protocol', 'docs/lan-dns.md'),
    ('dnsmasq', 'dnsmasq', 'Network', 'A lightweight DNS forwarder and cache, also capable of DHCP.', 'A lightweight DNS forwarder and cache, also capable of DHCP.', 'https://thekelleys.org.uk/dnsmasq/doc.html', 'Dnsmasq', 'bootstrap/dns/lan-dns.yml'),
    ('dns', 'DNS & home.arpa', 'Network', 'DNS translates a name into an address; home.arpa is reserved for home networks.', 'DNS translates a name into an address; home.arpa is reserved for home networks.', 'https://www.rfc-editor.org/rfc/rfc8375', 'Domain_Name_System', 'docs/lan-dns.md'),
    ('avahi', 'Avahi & multicast DNS', 'Network', 'Multicast DNS discovers local names without querying a central DNS server.', 'Multicast DNS discovers local names without querying a central DNS server.', 'https://avahi.org/', 'Avahi_(software)', 'bootstrap/web/site-trust.yml'),
    ('kubernetes', 'Kubernetes', 'Cluster', 'A control system that schedules containers and reconciles declared resources.', 'A control system that schedules containers and reconciles declared resources.', 'https://kubernetes.io/', 'Kubernetes', 'bootstrap/k3s/k3s.yml'),
    ('k3s', 'K3s', 'Cluster', 'A compact Kubernetes distribution with integrated components.', 'A compact Kubernetes distribution with integrated components.', 'https://docs.k3s.io/architecture', 'Kubernetes', 'config/k3s-releases.json'),
    ('sqlite', 'SQLite', 'Cluster', 'A transactional database stored in local files.', 'A transactional database stored in local files.', 'https://sqlite.org/', 'SQLite', 'bootstrap/storage/backup-k3s.sh'),
    ('containerd', 'containerd', 'Cluster', 'The container runtime that pulls images and manages running containers.', 'The container runtime that pulls images and manages running containers.', 'https://containerd.io/', 'Containerd', 'bootstrap/k3s/k3s-install.yml'),
    ('flannel', 'Flannel', 'Cluster', 'A network layer connecting pods across machines.', 'A network layer connecting pods across machines.', 'https://github.com/flannel-io/flannel', 'Kubernetes', 'bootstrap/k3s/k3s.yml'),
    ('coredns', 'CoreDNS', 'Cluster', 'A modular DNS server used for service discovery inside Kubernetes.', 'A modular DNS server used for service discovery inside Kubernetes.', 'https://coredns.io/', 'CoreDNS', 'bootstrap/k3s/k3s.yml'),
    ('traefik', 'Traefik', 'Access', 'A reverse proxy that selects a backend using the requested hostname and route.', 'A reverse proxy that selects a backend using the requested hostname and route.', 'https://doc.traefik.io/traefik/', 'Traefik', 'bootstrap/fleet/platform-security.yml'),
    ('tls', 'TLS & private CA', 'Access', "TLS encrypts traffic and verifies a server's identity using certificates.", "TLS encrypts traffic and verifies a server's identity using certificates.", 'https://www.openssl.org/', 'Public_key_infrastructure', 'bootstrap/web/make-site-ca.py'),
    ('rbac', 'Kubernetes RBAC', 'Access', 'Role-based access control limits what an identity can read or change.', 'Role-based access control limits what an identity can read or change.', 'https://kubernetes.io/docs/reference/access-authn-authz/rbac/', 'Role-based_access_control', 'apps/home-nexus/deploy/nexus.yaml.j2'),
    ('headlamp', 'Headlamp', 'Operations', 'A web interface for administering Kubernetes resources.', 'A web interface for administering Kubernetes resources.', 'https://headlamp.dev/', 'Kubernetes', 'bootstrap/headlamp/headlamp.yaml.j2'),
    ('metrics', 'metrics-server', 'Operations', 'Collects recent CPU and memory usage from cluster nodes.', 'Collects recent CPU and memory usage from cluster nodes.', 'https://github.com/kubernetes-sigs/metrics-server', 'Kubernetes', 'bootstrap/k3s/k3s.yml'),
    ('nginx', 'nginx', 'Operations', 'An HTTP server and reverse proxy.', 'An HTTP server and reverse proxy.', 'https://nginx.org/', 'Nginx', 'apps/home-nexus/web/nginx.conf'),
    ('python', 'Python', 'Operations', 'A general-purpose programming language.', 'A general-purpose programming language.', 'https://www.python.org/', 'Python_(programming_language)', 'apps/home-nexus/src/server.py'),
    ('localpath', 'Local-path storage', 'Storage', 'A provisioner that creates persistent storage on a particular node.', 'A provisioner that creates persistent storage on a particular node.', 'https://github.com/rancher/local-path-provisioner', 'Kubernetes', 'bootstrap/fleet/platform-security.yml'),
    ('ext4', 'ext4 & project quotas', 'Storage', 'A Linux filesystem with mechanisms for limiting directory-tree usage.', 'A Linux filesystem with mechanisms for limiting directory-tree usage.', 'https://docs.kernel.org/filesystems/ext4/', 'Ext4', 'bootstrap/storage/usb-volume.yml'),
    ('restic', 'restic', 'Recovery', 'An encrypted, deduplicating snapshot backup tool.', 'An encrypted, deduplicating snapshot backup tool.', 'https://restic.net/', 'Restic', 'bootstrap/storage/backup-k3s.sh'),
    ('age', 'age', 'Recovery', 'A small file-encryption format and tool.', 'A small file-encryption format and tool.', 'https://age-encryption.org/', 'Encryption', 'apps/home-access/docs/portable-secrets.md'),
    ('ansible', 'Ansible', 'Controller', 'Configuration automation expressed as repeatable playbooks.', 'Configuration automation expressed as repeatable playbooks.', 'https://docs.ansible.com/', 'Ansible_(software)', 'bootstrap/web/site-trust.yml'),
    ('ssh', 'OpenSSH', 'Controller', 'Encrypted remote administration with server identity verification.', 'Encrypted remote administration with server identity verification.', 'https://www.openssh.com/', 'OpenSSH', 'bootstrap/fleet/automation.yml'),
    ('git', 'Git & private GitHub', 'Controller', 'Version control records desired configuration and changes over time.', 'Version control records desired configuration and changes over time.', 'https://git-scm.com/', 'Git', 'AGENTS.md'),
    ('wsl', 'WSL & credential store', 'Controller', 'Windows Subsystem for Linux runs Linux tools on Windows.', 'Windows Subsystem for Linux runs Linux tools on Windows.', 'https://learn.microsoft.com/windows/wsl/', 'Windows_Subsystem_for_Linux', 'bootstrap/controller/controller_secrets.py'),
    ('flux', 'Flux', 'Planned', 'A GitOps reconciler that applies declared configuration from Git.', 'A GitOps reconciler that applies declared configuration from Git.', 'https://fluxcd.io/', 'GitOps', 'DEPLOYMENT.md'),
    ('sops', 'SOPS', 'Planned', 'Encrypts selected values in structured configuration files.', 'Encrypts selected values in structured configuration files.', 'https://getsops.io/', 'Information_security', 'AGENTS.md'),
    ('terraform', 'Terraform', 'Planned', 'Infrastructure as code for resources managed through provider APIs.', 'Infrastructure as code for resources managed through provider APIs.', 'https://developer.hashicorp.com/terraform', 'Terraform_(software)', 'AGENTS.md'),
    ('nvidia', 'NVIDIA GPU runtime', 'Compute', 'Drivers, container runtime integration and a device plugin expose GPUs to workloads.', 'Drivers, container runtime integration and a device plugin expose GPUs to workloads.', 'https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/', 'CUDA', 'docs/gpu.md'),
    ('helm', 'Helm', 'Cluster', 'A package manager that renders and releases Kubernetes resources.', 'A package manager that renders and releases Kubernetes resources.', 'https://helm.sh/', 'Helm_(package_manager)', 'bootstrap/k3s/k3s.yml'),
    ('servicelb', 'K3s ServiceLB', 'Access', 'A lightweight implementation of Kubernetes LoadBalancer services.', 'A lightweight implementation of Kubernetes LoadBalancer services.', 'https://docs.k3s.io/networking/networking-services', 'Load_balancing_(computing)', 'bootstrap/k3s/k3s.yml'),
    ('oci', 'OCI container images', 'Cluster', 'A standard format for packaging a process and its filesystem dependencies.', 'A standard format for packaging a process and its filesystem dependencies.', 'https://opencontainers.org/', 'Open_Container_Initiative', 'bootstrap/web/site-trust.yaml.j2'),
    ('yaml', 'YAML & manifests', 'Controller', 'A structured text format used to describe configuration.', 'A structured text format used to describe configuration.', 'https://yaml.org/', 'YAML', 'apps/home-nexus/deploy/nexus.yaml.j2'),
    ('web', 'HTML, CSS & JavaScript', 'Operations', "The browser's document, presentation and interaction technologies.", "The browser's document, presentation and interaction technologies.", 'https://developer.mozilla.org/en-US/docs/Web', 'Web_development', 'apps/home-nexus/web/nginx.conf'),
]

def catalog(site_path=None):
    path = Path(site_path or os.environ.get('NEXUS_SITE_CONFIG') or ROOT / 'config/nexus-site.json')
    site = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    overrides = site.get('technologies', {})
    if not isinstance(overrides, dict):
        raise ValueError('Site technologies must be an object')
    result = []
    for row in TECHNOLOGIES:
        item = {"id": row[0], "name": row[1], "layer": row[2], "summary": row[3], "role": row[4],
                "website": row[5], "wikipedia": "https://en.wikipedia.org/wiki/" + row[6],
                "wikiTopic": row[6].replace("_", " "), "config": row[7], "planned": row[2] == "Planned"}
        custom = overrides.get(row[0], {})
        if not isinstance(custom, dict) or set(custom) - {'name', 'role', 'website'}:
            raise ValueError('Site explanations may override only name, role and website')
        if any(not isinstance(value, str) or not value.strip() for value in custom.values()):
            raise ValueError('Site explanations must be nonempty text')
        if 'website' in custom and not custom['website'].startswith('https://'):
            raise ValueError('Technology website must use HTTPS')
        item.update(custom)
        result.append(item)
    return result
