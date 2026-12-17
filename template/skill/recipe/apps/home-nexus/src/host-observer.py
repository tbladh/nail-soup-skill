"""Write allowlisted operational facts; never credentials, journals or inventory."""
import datetime as dt
import json
import os
from pathlib import Path
import shutil
import socket
import ssl
import struct
import subprocess
import time


def show(unit, properties):
    result = subprocess.run(["systemctl", "show", unit, *["--property=" + p for p in properties]],
                            capture_output=True, text=True, timeout=5, check=True)
    return dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)


def dns(address, tcp=False, domain="demo.apps.home.arpa"):
    query_id = os.urandom(2)
    name = b"".join(bytes([len(p)]) + p.encode() for p in domain.split(".")) + b"\0"
    packet = query_id + struct.pack("!5H", 0x100, 1, 0, 0, 0) + name + struct.pack("!HH", 1, 1)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM if tcp else socket.SOCK_DGRAM) as sock:
        sock.settimeout(3)
        sock.connect((address, 53))
        if tcp:
            sock.sendall(struct.pack("!H", len(packet)) + packet)
            prefix = sock.recv(2)
            length = struct.unpack("!H", prefix)[0]
            response = b""
            while len(response) < length:
                block = sock.recv(length - len(response))
                if not block:
                    raise OSError("Incomplete DNS response")
                response += block
        else:
            sock.send(packet)
            response = sock.recv(4096)
        return response[:2] == query_id and response[3] & 15 == 0 and struct.unpack("!H", response[6:8])[0] > 0


def observe(address, probe_domain="demo.apps.home.arpa"):
    out = {"observedAt": dt.datetime.now(dt.timezone.utc).isoformat(), "services": {}}
    try:
        routes=json.loads(subprocess.check_output(['ip','-j','route','show','default'],text=True,timeout=3))
        routes=sorted(routes,key=lambda r:r.get('metric',0))
        out['network']={'expectedManagementAddress':address,
                        'defaultRoutes':[{k:r.get(k) for k in ('dev','prefsrc','gateway','metric')} for r in routes]}
    except (OSError,ValueError,subprocess.SubprocessError):
        out['network']={'error':'Routing observation unavailable'}
    for label, unit in [("dns", "nail-soup-dns.service"), ("k3s", "k3s.service"), ("mdns", "avahi-daemon.service"),
                        ("backup", "nail-soup-backup.service"), ("backupTimer", "nail-soup-backup.timer")]:
        try:
            out["services"][label] = show(unit, ["ActiveState", "SubState", "Result", "ExecMainStatus", "ExecMainExitTimestamp", "NextElapseUSecRealtime"])
        except (OSError, subprocess.SubprocessError):
            out["services"][label] = {"error": "Observation unavailable"}
    out["dns"] = {}
    for mode in ("udp", "tcp"):
        try:
            out["dns"][mode] = dns(address, mode == "tcp", domain=probe_domain)
        except (OSError, ValueError, struct.error):
            out["dns"][mode] = False
    try:
        out["dns"]["upstream"] = dns(address, domain="example.com")
    except (OSError, ValueError, struct.error):
        out["dns"]["upstream"] = False
    backup = out["services"].get("backup", {})
    try:
        result = subprocess.run(["date", "--date=" + backup.get("ExecMainExitTimestamp", ""), "+%s"], capture_output=True, text=True, timeout=3, check=True)
        backup["lastExitEpoch"] = int(result.stdout)
    except (ValueError, subprocess.SubprocessError):
        backup["lastExitEpoch"] = None
    out["disks"] = []
    for label, mount in [("System", "/"), ("USB backup and workload storage", "/srv/nail-soup-backup")]:
        mounted = mount == "/" or os.path.ismount(mount)
        entry = {"name": label, "mounted": mounted}
        if mounted:
            total, used, free = shutil.disk_usage(mount)
            entry.update(total=total, used=used, free=free)
        out["disks"].append(entry)
    return out


if __name__ == "__main__":
    import sys
    destination = Path("/var/lib/nail-soup-observer/status.json")
    result = observe(sys.argv[1], sys.argv[2] if len(sys.argv)>2 else "demo.apps.home.arpa")
    temporary = destination.with_suffix(".tmp")
    temporary.write_text(json.dumps(result))
    temporary.chmod(0o644)
    temporary.replace(destination)
