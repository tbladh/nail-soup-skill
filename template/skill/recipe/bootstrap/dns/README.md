# LAN and independent backup DNS

Primary DNS runs outside Kubernetes. Raspberry Pi media preparation and host-key handoff are a separate enrollment flow; see docs/pi-backup-dns.md.

Follow [the owning runbook](../../docs/lan-dns.md) for prerequisites, inputs, retry
behaviour, verification and recovery. Commands run from the repository root; choose
the intended inventory explicitly. [Bootstrap index](../README.md).

## Maintained files

- [lan-dns.yml](lan-dns.yml)
- [pi-dns-flash.ps1](pi-dns-flash.ps1)
- [pi-dns-handoff.py](pi-dns-handoff.py)
- [pi-dns-image.py](pi-dns-image.py)
- [pi-dns-prepare.py](pi-dns-prepare.py)
- [pi-dns-retire-seed.py](pi-dns-retire-seed.py)
- [pi-dns-status.yml](pi-dns-status.yml)
