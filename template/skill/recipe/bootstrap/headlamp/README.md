# Headlamp deployment and SSO

Own Headlamp deployment, routes and exact-subject Kubernetes authorization. Enroll the client and API trust before publishing; do not use a privileged shared service-account fallback.

Follow [the owning runbook](../../docs/headlamp.md) for prerequisites, inputs, retry
behaviour, verification and recovery. Commands run from the repository root; choose
the intended inventory explicitly. [Bootstrap index](../README.md).

## Maintained files

- [headlamp-api-oidc.yml](headlamp-api-oidc.yml)
- [headlamp-backend-check.py](headlamp-backend-check.py)
- [headlamp-client.py](headlamp-client.py)
- [headlamp-client.yml](headlamp-client.yml)
- [headlamp.yaml.j2](headlamp.yaml.j2)
- [headlamp.yml](headlamp.yml)
