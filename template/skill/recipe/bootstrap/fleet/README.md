# Host enrollment and maintenance

Discover hardware and pin host identities before provisioning. Maintenance playbooks use the selected inventory and preserve independent recovery access.

Follow [the owning runbook](../../docs/operations.md) for prerequisites, inputs, retry
behaviour, verification and recovery. Commands run from the repository root; choose
the intended inventory explicitly. [Bootstrap index](../README.md).

## Inspect a reachable host

Start discovery on the controller as boot begins. Retry during installation
and reboot, allowing time for DHCP, network association and SSH startup.
Proceed as soon as the intended host is reachable. If discovery stalls, inspect
the controller route and LAN observations before asking for intervention. Check known
hostnames and addresses, then browse for `_nail-soup._tcp` using
`dns-sd -B _nail-soup._tcp local.` where Bonjour is available. Use host-side LAN
discovery on Windows if WSL cannot receive the LAN's multicast. If discovery is empty,
check available DHCP leases and neighbor entries on the verified LAN. Compare
candidates with recorded host information and test SSH reachability at the
candidate addresses. Verify identity before trusting an endpoint.

Run `probe.py` from a POSIX controller environment with the resolved address and
the site's `--identity`. On Windows use WSL for the probe, passing the verified
IPv4 address if host-side multicast names do not resolve there. Use `--enroll`
only when establishing a new host pin for the uniquely identified target during
initial enrollment. For an existing Linux install, use its authorized SSH account
and inspect the OS and hardware directly. The fleet probe reports architecture,
CPU, memory, disks, GPU and network facts for role selection. If the machine is
online without verified SSH access, diagnose reachability from the controller.
When intervention is necessary, ask for the physical or access step that unblocks
it. Collect diagnostic output yourself through trusted access.

## Maintained files

- [automation.yml](automation.yml)
- [maintenance-reboot.yml](maintenance-reboot.yml)
- [maintenance-snapshot.py](maintenance-snapshot.py)
- [management-route.yml](management-route.yml)
- [platform-security.yml](platform-security.yml)
- [probe.py](probe.py)
- [security-packages.yml](security-packages.yml)
