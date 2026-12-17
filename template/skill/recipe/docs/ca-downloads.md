# Public certificate download service

This service distributes public CA certificates and enrollment instructions. It
does not issue certificates and must never contain a CA signing private key.
Use the existing CA enrollment runbook for signing and leaf-certificate renewal.

## Ownership and deployment

The `trust-downloads` Deployment runs one nginx container. Its Service selects
`app: trust-downloads` and forwards to port 8080. Public download files live in
`ca-downloads`; nginx configuration lives in `ca-downloads-config`.
The workload uses the default ServiceAccount with token automount disabled and
has no host directories or persistent volumes. The template is
`bootstrap/web/ca-downloads.yaml.j2`; its apply owner is `platform-system-trust`.

Home Nexus is a separate `home-nexus` Deployment containing nginx and its loopback
Python API. `home-portal` selects that workload on port 8081, with application-owned
code/configuration. Nexus mounts the public root certificate for outbound trust;
this shared public material does not couple application releases.

Routine release commands, from an authorized controller with verified inventory:

```bash
ansible-playbook -i <site-inventory> bootstrap/web/ca-downloads.yml
ansible-playbook -i <site-inventory> bootstrap/nexus/nexus-ui.yml
```

The first updates only CA nginx configuration/workload while retaining existing
public certificates. The second updates only Nexus. `site-trust.yml` is full
bootstrap/enrollment orchestration, not a routine independent release command.
It publishes trust files, manages ingress and deploys Nexus before checking URLs.

## Readiness, verification and recovery

CA readiness checks the certificate download. Nexus readiness waits for its first
snapshot and catalogue; liveness remains a process check. Both nginx containers
allow a 10-second shutdown drain; the Nexus API allows 12 seconds, within a
45-second pod termination budget. Recheck these timings against observed routing
behaviour when changing ingress. They do not guarantee availability under every
network failure. Shared host/ingress failures remain separate resilience concerns.

```bash
ansible-playbook -i <site-inventory> bootstrap/nexus/nexus-preview.yml
ansible-playbook -i <site-inventory> bootstrap/web/web-isolation-verify.yml
# Explicitly exercises both rolling restarts:
ansible-playbook -i <site-inventory> bootstrap/web/web-isolation-verify.yml -e web_exercise_redeploy=true
```

The read-only check verifies selectors, configuration and privilege separation.
The restart option verifies pod replacement, unchanged neighbour pod identity,
and sampled responses from both Services. Also verify the actual site URLs with
normal certificate validation and compare expected public certificate fingerprints.
Record dated results under `.operations/`, not in this runbook.

For rollback, restore a known-good revision of the affected service, apply its
own release command and check both endpoints. Preserve existing volumes, private
keys and public trust. Do not combine independent workloads to perform a routine
rollback. Site-specific emergency snapshots and cutover notes belong in the local
operations index referenced by root `AGENTS.md`.
