# Bootstrap and platform operations

Select the operator's inventory, controller and recovery locations before executing
commands. Check hardware capabilities separately from the chosen host roles.

| Concern | Runbook |
| --- | --- |
| Installation media | [installer](installer/README.md) |
| Host discovery and enrollment | [fleet](fleet/README.md) |
| K3s lifecycle | [k3s](k3s/README.md) |
| GPU support | [GPU](gpu/README.md) |
| LAN resolvers | [DNS](dns/README.md) |
| Backups and volumes | [storage](storage/README.md) |
| Controller recovery | [controller](controller/README.md) |
| Trust and ingress | [web](web/README.md) |
| Home Nexus | [Nexus](nexus/README.md) |
| Home Access | [Home Access](home-access/README.md) |
| Observability | [observability](observability/README.md) |
| Optional model services | [AI](ai/README.md) |

Use [installation verification](../docs/installation-verification.md) to check
node readiness, persistence, authentication, telemetry and recovery. No previous
installation's outcomes establish readiness for this site. Physical installation
requires exact machine/disk designation; preserve an independent recovery route.
