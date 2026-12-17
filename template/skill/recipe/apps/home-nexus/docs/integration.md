# Integration

Nexus exposes fixed read-only GET endpoints through nginx: projected snapshots,
security tasks, review inputs/outputs and allowlisted source/catalogue data. It is
not a general Kubernetes proxy, host command interface or secret retrieval service.
The exact allowed routes are declared in `web/nginx.conf` and `src/server.py`.

Runtime membership comes from Kubernetes discovery. Application ingress annotations
may supply non-secret display names/descriptions/technology IDs as documented in
the [Nexus runbook](../../../docs/nexus.md). Host evidence is supplied by the owning
observer services, with freshness and source failures preserved.

Nexus's LAN-readable projection policy does not apply to private telemetry, Home
Access, credentials or administrator operations. Follow the platform's
[deployment](../../../DEPLOYMENT.md) and
[observability](../../../docs/application-observability.md) contracts for shared
integration. Any future authenticated/mutating API needs its own reviewed contract.
