# K3s lifecycle

Install and upgrade K3s from verified version pins. Included install/upgrade task files belong to the owning lifecycle playbook.

Follow [the owning runbook](../../docs/security-maintenance.md) for prerequisites, inputs, retry
behaviour, verification and recovery. Commands run from the repository root; choose
the intended inventory explicitly. [Bootstrap index](../README.md).

## Maintained files

- [k3s-install.yml](k3s-install.yml)
- [k3s-upgrade-node.yml](k3s-upgrade-node.yml)
- [k3s-upgrade.yml](k3s-upgrade.yml)
- [k3s.yml](k3s.yml)
