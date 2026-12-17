# Home Access deployment

Own cluster installation and backup integration. Application runtime, migrations, tests and release builds remain under apps/home-access/.

Follow [the owning runbook](../../apps/home-access/docs/deployment.md) for prerequisites, inputs, retry
behaviour, verification and recovery. Commands run from the repository root; choose
the intended inventory explicitly. [Bootstrap index](../README.md).

## Maintained files

Use [service sign-in and authorization](service-sso.md) to choose each consumer's
integration, explain first-login behaviour and verify its authorization boundary.

- [home-access-backup.py](home-access-backup.py)
- [home-access-backup.yml](home-access-backup.yml)
- [home-access.yml](home-access.yml)
