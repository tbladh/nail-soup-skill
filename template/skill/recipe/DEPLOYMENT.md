# Deploy an application to the home LAN

Use this guide when working in a separate application repository and the operator asks to deploy it to the local network. This repository provides the cluster integration and operations workflow. The application keeps its own source, builds, and release procedure.

Read this repository's [AGENTS.md](AGENTS.md), [bootstrap overview](bootstrap/README.md), and [operations guide](docs/operations.md) before making infrastructure changes. Treat the current files as authoritative on every deployment; another agent may have maintained the platform since your last visit.

## Give an application agent this brief

Substitute the application and controller locations. These are local operator inputs, not paths to commit into shared examples.

> Deploy this application to my home LAN using the authorized platform repository at `<controller checkout>`. Read its AGENTS.md and DEPLOYMENT.md and follow the linked runbooks. Keep application source, builds, and release procedures in this application repository, and keep shared platform integration in the selected platform repository. Verify the cluster target before changes, preserve existing SSH trust and the existing CA, and use a pinned application release. Apply the authorized deployment, verify the HTTPS endpoint from a LAN client, and record how to update and roll back. Ask only for missing decisions or credentials that prevent progress. Enter secrets through a terminal or credential store, never through chat or tracked files.

Include the desired application name and result. Specify a hostname, authentication, persistent data, or GPU requirement when those matter. Default the audience to the home LAN. Public exposure requires a separate operator decision.

## Ownership across the repositories

Repository-owned shared applications may instead live under `apps/<name>/` with
their own development and release instructions; see [application ownership](apps/README.md).
The same division of application/platform resources applies across these directory
boundaries. Independent products retain their own repositories.

| Application repository | Platform repository |
| --- | --- |
| Application source, container build, tests, and release instructions | Host provisioning, cluster lifecycle, and shared services |
| Application deployment manifests or chart, including ports, health probes, resource requests, configuration schema, and migrations | Platform deployment reference to a pinned application release and the configuration needed to integrate it |
| Application data requirements, backup/restore procedure, and compatible rollback versions | Shared ingress, LAN naming, certificate enrollment, portal, and backup integration |

Assign each resource one configuration owner. Record which repository and path owns each deployed resource; do not copy independently maintained versions of the same manifest into both repositories. Use an immutable image digest or other immutable release reference. Application images must be obtainable by the cluster; a controller-local image is insufficient unless a repeatable, verified import procedure is part of the release.

Keep ordinary inventory, addresses and topology in version-controlled configuration when reviewed as non-secret. Keep credentials, private keys, credential-bearing kubeconfigs and personal controller paths in ignored local configuration. Record generic deployment configuration and release references in Git. Creating or pushing a remote requires the operator's authorization under AGENTS.md.

## Connect through the existing controller

Use an authorized controller on the management LAN or private VPN. On Windows, execute administration inside Ubuntu WSL with the controller checkout on the Linux filesystem. Access to the controller's automation key grants host administration on enrolled nodes; use scoped deployment credentials where available.

Resolve the site's existing inventory from its operator-owned configuration. The
repository directory name and inventory location are operator choices; do not
infer either from a different installation. Do not probe a new fleet, reselect the
control plane, reinstall K3s, or restore a different bundle as part of an ordinary
application deployment.

From a shell inside the controller checkout:

```bash
# Set this to the existing inventory recorded for the selected site.
PLATFORM_INVENTORY='<selected site inventory path>'
# Reuse the controller's existing agent when its environment was saved here.
if [ -f .local/agent.env ]; then
  source .local/agent.env >/dev/null
fi
ssh-add -l
ansible-inventory -i "$PLATFORM_INVENTORY" --graph
ansible -i "$PLATFORM_INVENTORY" all --become \
  -m ansible.builtin.command -a 'id -u'
ansible -i "$PLATFORM_INVENTORY" control --become \
  -m ansible.builtin.command -a 'k3s kubectl get nodes -o wide'
ansible -i "$PLATFORM_INVENTORY" control --become \
  -m ansible.builtin.command -a 'k3s kubectl get pods -A'
```

These commands inspect access and health. Ansible's command module may report `CHANGED` even for these read-only commands. Keep output containing live topology in the operator session, outside tracked records.

If the SSH agent is unavailable or the key is locked, follow
[portable secrets and controller handoff](apps/home-access/docs/portable-secrets.md)
using the operator-designated archive and explicit restore mappings. Explain the
protected terminal prompts. Do not print or extract secrets to work around an
access failure. On WSL installations using Windows
Credential Manager, preserve the configured Python bridge. If required, set
`NAIL_SOUP_WINDOWS_PYTHON` to the authorized Windows Python executable locally;
this is an integration variable, not a required checkout or cluster name.

If a `.local` node name fails to resolve, distinguish name resolution from SSH key verification and HTTPS trust. Check the inventory's recorded address and verify it against the current cluster or another trusted source. Use a controller-local mapping or an explicit address with the original pinned SSH host-key alias. Never disable strict host-key checking or accept a replacement key silently. Controller mappings must follow reserved addresses and be updated when those addresses change.

The commands above use Kubernetes through the control plane's SSH connection and do not require a copied admin kubeconfig. If direct `kubectl` is used instead, resolve and verify its context and API endpoint first and keep its credential protected. Headlamp authorizes the explicitly configured human subject through native SSO
and Kubernetes RBAC; its service account is unprivileged. Use the independent
controller workflow for these deployment commands, not a browser session.

## Prepare the deployment

1. Inspect both working trees and identify the current application release and relevant platform configuration. Preserve unrelated work. Serialize changes to shared platform files and live infrastructure; if another agent is changing them, coordinate before applying.
2. Resolve the application port, health endpoint, image architecture, resource requests, namespace, and replica count from the application. Check available node capacity. Request GPU placement only after the platform advertises and has validated the required GPU capability.
3. Identify persistent data and migrations before applying. Record the data owner, backup coverage, restore procedure, and rollback compatibility. Do not assume a K3s datastore backup includes application volumes. Inspect the selected storage and backup destinations; copies on the same physical drive share a failure domain.
4. Choose a distinct LAN hostname and determine who may access the service. LAN-only networking does not provide application authentication. Use existing credential references or the protected credential store for required secrets; prevent their inclusion in rendered diffs and logs.
5. Prepare a repeatable application release and the platform integration. Preview manifests and use syntax, dry-run, or Ansible check/diff where supported. Inspect secret-free changes and the intended targets before applying. Record the previous working release and a rollback procedure, including data implications.

## Integrate with the platform

For new services, prefer `<app>.apps.home.arpa` using [the LAN DNS and wildcard TLS runbook](docs/lan-dns.md). Once the client uses that DNS resolver, wildcard resolution and Traefik's default certificate remove the need for per-app DNS records, multicast advertisements, and certificate changes. Add the application's HTTPS route using the documented Traefik annotations. Existing `.local` endpoints remain available during migration. The checklist below describes the legacy per-hostname integration when `.local` is explicitly required.

Use the site's configured deployment owner. Do not assume GitOps reconciliation or image building happens automatically merely because the recipe includes that option. See [the operations guide](docs/operations.md).

A new HTTPS service currently needs coordinated changes for:

- Application Deployment, Service, configuration, and any persistent-volume claims in its namespace.
- Traefik routing and required authentication.
- LAN name advertisement on the shared ingress host.
- A certificate covering the new hostname, signed by the existing root, and the appropriate namespace-local TLS Secret.
- A portal link and a matching useful health check once the service works.

The current shared implementation is in `bootstrap/web/demo.yml`, `bootstrap/web/site-trust.yml`, `bootstrap/web/site-trust.yaml.j2`, `apps/home-nexus/web/home.html`, `apps/home-nexus/web/status.js`, and `bootstrap/web/site-web.conf`. Certificate hostnames are currently explicit in `bootstrap/web/make-site-ca.py`. These are examples and shared resources, not a generic application deployment command. Add repeatable integration for the new service without replacing existing routes, certificate names, or portal entries. Preserve the root CA and existing client trust. Keep application-specific build and release steps in the application repo.

Follow the [certificate runbook](bootstrap/web/README.md) when issuing or deploying certificates. Keep signing keys outside the cluster. Refresh and verify the selected encrypted recovery export after changing material it covers; preview the protected passphrase prompts and retain separate offline CA custody. Do not apply a shared playbook until its effect on existing services has been reviewed.

An application deployment request authorizes its ordinary reversible integration and verification. Follow AGENTS.md for destructive operations, host access changes, public exposure, and publication. Do not make unrelated platform upgrades as part of a deployment.

## Verify and hand back

Wire application telemetry according to [the observability integration contract](docs/application-observability.md).
Keep SDK instrumentation, structured log fields, metrics, tracing configuration,
dashboards and alert definitions in the application repository. Register only
shared scrape targets/access rules and pinned integration references here. Verify
actual log, metric and trace arrival with a synthetic request; deployed collectors
alone do not establish application coverage.

Maintain `home.apps.home.arpa` and its architecture view as part of every deployment. They are the living documentation of the platform. Register user-facing service links and useful health checks, verify automatic workload/node discovery, and update technology and configuration explanations when the design changes. Only infrastructure and key operational interfaces belong in this repository. Keep independent applications, deployment manifests, and build/release ownership with their application repositories; record only necessary shared platform integration references here. A deployment is not complete until the nexus reflects it.

Check rollout completion, readiness, scheduling, and relevant events. Make a representative request to the application, verify required authentication, and check its actual data behavior. Confirm existing shared services still work after shared configuration changes.

From a LAN client, verify hostname resolution and HTTPS using normal certificate validation against the existing CA. A controller test using `curl --resolve` can isolate routing and TLS, but does not prove client name discovery. Do not use disabled certificate validation as acceptance evidence. If client trust is missing, use the published CA enrollment procedure and independently verify the root fingerprint.

Record the following in the owning repositories' deployment documentation, keeping live controller details in `.local/` or protected operator records:

- Application source revision, immutable release reference, and owning manifest paths.
- Endpoint, audience, authentication, and expected behavior.
- Verification performed and any limitations, including client discovery or data recovery gaps.
- Update and rollback commands, prior release reference, and migration or storage constraints.
- Application data backup ownership and restore procedure when applicable.

End the handoff with the working URL, deployed version, verification result, and any remaining operator action. Keep this platform repository independently usable and maintained for the next application deployment.
