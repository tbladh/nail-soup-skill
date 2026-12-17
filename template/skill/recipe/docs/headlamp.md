# Headlamp SSO and Kubernetes administration

Owner: platform maintainer. Deployment and routes: `bootstrap/headlamp/headlamp.yml` and
`headlamp.yaml.j2`. Native Headlamp OIDC authenticates through Home Access using
authorization code, S256 PKCE and an exact registered callback. Kubernetes validates
issuer, signature, audience `headlamp`, expiry and the explicitly configured human
subject. Usernames are `home-access:<subject>`; never bind privileges to a display
name, email, arbitrary role claim or the first user to visit.

The operator's explicit User binding grants `cluster-admin`, including Secrets,
workload writes, logs and exec. Headlamp's own service account has no resource
permissions. Never enable proxy authentication or shared service-account fallback
for this deployment. Native OIDC serves a public sign-in shell, not anonymous
cluster data. NetworkPolicy still limits ingress to Traefik. A legacy hostname
redirects to the canonical origin so callbacks and cookies stay on one origin.

Home Access ID and access tokens expire after two minutes; renewal checks current
account state. Kubernetes validates JWTs offline: revocation of a previously issued
token is bounded by expiry (plus verifier clock tolerance), not instantaneous.
Removing the Kubernetes User binding removes that authorization immediately. Other
Home Access users, including the temporary maintenance identity, receive no Headlamp
administration merely because they can sign in. The API additionally requires the
configured human subject for this client. The independent SSH/client-certificate
controller remains the emergency route, without a Home Access dependency.

## Install and reconcile

Use the selected site's pinned controller and inventory. Copy
`config/headlamp-access.example.json` into private site configuration, replace its
placeholder with the exact existing human operator subject and supply the existing
public CA file. This policy is non-secret; client secrets are generated on the
control host, owner-only under `/etc/home-headlamp-sso`, and never displayed.
Identity must already be in its explicit Identity stage and configured for short
ID-token lifetimes before adding Kubernetes trust.

```bash
ansible-playbook -i <site-inventory> bootstrap/headlamp/headlamp-client.yml \
  -e headlamp_access_config=<site-policy>
ansible-playbook -i <site-inventory> bootstrap/headlamp/headlamp-api-oidc.yml \
  -e headlamp_access_config=<site-policy> -e headlamp_ca_file=<public-ca>
ansible-playbook -i <site-inventory> bootstrap/headlamp/headlamp.yml \
  -e headlamp_access_config=<site-policy> -e headlamp_ca_file=<public-ca>
```

Client registration is safe to retry: existing secrets and exact client policy are
verified, never silently replaced. The Home Access encrypted backup includes the
client's protected credential directory; its scratch restore verifies it byte for
byte. No manual secret-bundle edit is required. Existing bundles may contain a
retired viewer password; retain historical recovery material until an explicit
bundle cleanup. No current Headlamp route accepts it.

The API prerequisite refuses overlapping OIDC owners, verifies issuer discovery
with the existing CA, takes a current datastore/token backup, and scratch-restores
it using `verify-k3s-backup.py`. Its additive K3s drop-in preserves current options
and certificate authentication. The single control plane restarts briefly. On API
readiness failure it restores the prior drop-in and restarts through independent
SSH. Subsequent unchanged reconciliations do not restart K3s. Keep backup mount and
password-file references aligned with the selected site's backup configuration.

Headlamp deployment previews only its own resources and explicitly takes over the
former Headlamp resource fields. CA and shared application ingress playbooks no
longer own its Deployment or HTTPS routes. The old service-account viewer binding
is removed only after native OIDC is ready and old pods have drained. Authentication
gates and redirects are changed last, after management-only probes demonstrate
anonymous and forged-header denial. A failed backend rollout must retain the
existing route gate. `headlamp-backend-check.py` uses a temporary loopback
port-forward and always terminates it; it does not leave a reader bypass behind.
The pinned Headlamp release receives its client secret from a Secret-backed
environment variable, never a literal argument. Writable plugin/cache paths are
inside bounded `/tmp`, preserving the read-only root. Secrets reload on pod replacement; the
Secret resourceVersion is part of the pod template to trigger it.

## Verify and recover

Verify real password/SSO login, token renewal, subject mapping and a reversible
namespace-scoped ConfigMap write/read/delete. Verify anonymous API denial, forged
headers, a different Home Access subject, and a token issued for another client.
Check `kubectl auth can-i '*' '*' --as=home-access:<operator-subject>` and deny
resource access for `system:serviceaccount:platform-system:headlamp`. Do not count
impersonated RBAC checks alone as live OIDC acceptance. Verify K3s node readiness,
logs/audit arrival, canonical/legacy URLs and the Nexus service/catalogue afterward.

To remove web administration, delete only `home-access-headlamp-operator`; controller
credentials continue working. Restore the desired known-good Headlamp manifest and
image through its own playbook. To remove issuer trust, restore/remove only the
owned `80-headlamp-oidc.yaml` drop-in over SSH and restart K3s; preserve datastore,
server token, keys and all other drop-ins. Do not recover authentication by deleting
state or granting a shared service account cluster-admin. For a full rebuild,
restore the protected client directory and Home Access state from its encrypted
snapshot before reconciling; recovery must preserve existing signing/session keys.

References: [Headlamp OIDC](https://headlamp.dev/docs/latest/installation/in-cluster/oidc/),
[Kubernetes authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/).
