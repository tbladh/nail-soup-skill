#!/usr/bin/env python3
"""Read hardware facts over verified SSH and write a K3s inventory."""

import argparse
import json
import os
from pathlib import Path
import pty
import re
import select
import subprocess
import sys
import time


REMOTE = r"""
import json, os, platform, socket, subprocess
from pathlib import Path

disks = json.loads(subprocess.check_output(['lsblk', '-Jbd', '-o', 'NAME,TYPE,SIZE,ROTA,TRAN'], text=True))
graphics = []
for line in subprocess.check_output(['lspci', '-Dnn'], text=True).splitlines():
    if any(code in line for code in ('[0300]:', '[0302]:', '[0380]:')):
        graphics.append(line)
model = Path('/sys/class/dmi/id/product_name')
cpu_info = Path('/proc/cpuinfo').read_text()
cpu_model = next((value.strip() for line in cpu_info.splitlines()
                  for key, separator, value in [line.partition(':')]
                  if separator and key.strip() == 'model name'), '')
print(json.dumps({
    'hostname': socket.gethostname(),
    'address': os.environ['SSH_CONNECTION'].split()[2],
    'architecture': platform.machine(),
    'model': model.read_text().strip() if model.exists() else '',
    'cpus': os.cpu_count(),
    'cpu_model': cpu_model,
    'memory_mib': int(Path('/proc/meminfo').read_text().split()[1]) // 1024,
    'disks': [disk for disk in disks['blockdevices'] if disk['type'] == 'disk'],
    'graphics': graphics,
    'nvidia': any('[10de:' in line for line in graphics),
}))
"""


def discover_hosts():
    # dns-sd buffers browse output when stdout is a pipe.
    master, terminal = pty.openpty()
    output = bytearray()
    try:
        with subprocess.Popen(["dns-sd", "-B", "_nail-soup._tcp", "local."], stdout=terminal) as browse:
            try:
                deadline = time.monotonic() + 6
                while select.select([master], [], [], max(0, deadline - time.monotonic()))[0]:
                    output.extend(os.read(master, 8192))
                    if time.monotonic() >= deadline:
                        break
            finally:
                browse.terminate()
        if browse.returncode != -15:
            raise SystemExit(f"DNS-SD browsing exited with status {browse.returncode}")
    finally:
        os.close(terminal)
        os.close(master)
    hosts = set()
    for line in output.decode().splitlines():
        event = re.search(r"\b(Add|Rmv)\b.*\b(home-[0-9a-f]{8})\s*$", line)
        if event:
            name = f"{event[2]}.local"
            if event[1] == "Add":
                hosts.add(name)
            else:
                hosts.discard(name)
    return sorted(hosts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hosts", nargs="*", help=".local names or IPv4 addresses")
    parser.add_argument("--discover", action="store_true", help="Use Bonjour to find installed hosts on the LAN")
    parser.add_argument("--enroll", action="store_true", help="Remember new SSH host keys during initial bootstrap")
    parser.add_argument("--expected", type=int, help="Require this many distinct hosts before proceeding")
    parser.add_argument("--server", help="Explicit control-plane host, as listed in hosts")
    parser.add_argument("--inventory", type=Path, help="Write a new Ansible inventory to this path")
    parser.add_argument("--identity", type=Path, help="SSH private key or public key backed by an SSH agent")
    args = parser.parse_args()
    if args.discover and args.hosts:
        parser.error("Choose --discover or list specific host addresses")
    if args.discover:
        args.hosts = discover_hosts()
    if not args.hosts:
        parser.error("No hosts found. Check Ethernet and first boot, or pass their IPv4 addresses")
    if args.expected is not None and len(set(args.hosts)) != args.expected:
        parser.error(f"Expected {args.expected} hosts, found: {', '.join(args.hosts)}")
    if any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*", host) for host in args.hosts):
        parser.error("Enter .local names or IPv4 addresses without a username or port")
    if args.server and args.server not in args.hosts:
        parser.error("--server must match one of the listed hosts")

    root = Path(__file__).resolve().parents[2]
    if not args.identity and ((root / ".recipe-origin.json").exists() or (root / "SITE.md").exists()):
        parser.error("Pass --identity for the selected site.")
    identity = args.identity or Path.home() / ".ssh/nail-soup"
    if args.identity is None and not identity.is_file():
        identity = identity.with_suffix(".pub")
    identity = identity.expanduser().resolve()
    if not identity.is_file():
        parser.error(f"SSH identity not found at {identity}. Build the installer first or pass --identity")
    host_key_policy = "accept-new" if args.enroll else "yes"
    facts = {}
    for host in args.hosts:
        result = subprocess.run([
            "ssh", "-4", "-o", "BatchMode=yes", "-o", f"StrictHostKeyChecking={host_key_policy}",
            "-o", "HostKeyAlgorithms=ssh-ed25519",
            "-o", "IdentitiesOnly=yes", "-o", "ConnectTimeout=5", "-i", identity,
            f"infra@{host}", "python3 -",
        ], input=REMOTE, text=True, stdout=subprocess.PIPE, check=True)
        facts[host] = json.loads(result.stdout)

    names = {node["hostname"] for node in facts.values()}
    if len(names) != len(facts) or any(node["architecture"] != "x86_64" for node in facts.values()):
        parser.error("This bootstrap requires unique x64 hosts")
    server = args.server or min(facts, key=lambda host: (
        facts[host]["nvidia"], -facts[host]["memory_mib"], -facts[host]["cpus"], host,
    ))
    print(json.dumps({"server": server, "hosts": facts}, indent=2))
    if args.inventory:
        groups = {"control": {"hosts": {}}, "workers": {"hosts": {}}}
        for endpoint, node in facts.items():
            group = "control" if endpoint == server else "workers"
            groups[group]["hosts"][node["hostname"]] = {
                "ansible_host": endpoint,
                "node_ipv4": node["address"],
                "nvidia_detected": node["nvidia"],
            }
        inventory = {"all": {"vars": {
            "ansible_user": "infra",
            "ansible_ssh_private_key_file": str(identity),
            "ansible_ssh_common_args": (
                "-4 -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o HostKeyAlgorithms=ssh-ed25519"
            ),
        }, "children": groups}}
        with args.inventory.open("x") as output:
            json.dump(inventory, output, indent=2)
            output.write("\n")
        print(f"Inventory written to {args.inventory}", file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Discovery failed: {error}") from None
