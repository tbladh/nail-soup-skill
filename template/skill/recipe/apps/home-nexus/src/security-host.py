"""Local APT evidence only; never installs packages or refreshes repositories."""
import datetime as dt
import csv
import json
from pathlib import Path
import socket
import subprocess
import re
from go_buildinfo import infrastructure_builds


def observe():
    out = {'node': socket.gethostname(), 'observedAt': dt.datetime.now(dt.timezone.utc).isoformat(),
           'securityUpdates': [], 'rebootRequired': Path('/run/reboot-required').exists()}
    out['builds'] = infrastructure_builds()
    try:
        value=subprocess.check_output(['alloy','--version'],text=True,stderr=subprocess.DEVNULL,timeout=5)
        match=re.search(r'\bv?(\d+\.\d+\.\d+)\b',value)
        out['alloyVersion']=match[1] if match else None
    except (OSError,subprocess.SubprocessError):
        out['alloyVersion']=None
    try:
        import apt
        import apt_pkg
        cache = apt.Cache()
        for pkg in cache:
            if not pkg.is_installed:
                continue
            fixes = [v for v in pkg.versions if apt_pkg.version_compare(v.version, pkg.installed.version) > 0
                     and any('security' in o.archive.lower() for o in v.origins)]
            if fixes:
                out['securityUpdates'].append({'package': pkg.name, 'installed': pkg.installed.version,
                                               'fixed': fixes[0].version})
        out['aptReadable'] = True
    except Exception:
        out['aptReadable'] = False
    stamp = Path('/var/lib/apt/periodic/update-success-stamp')
    out['packageListsUpdatedAt'] = dt.datetime.fromtimestamp(stamp.stat().st_mtime, dt.timezone.utc).isoformat() if stamp.exists() else None
    try:
        release = dict(line.split('=', 1) for line in Path('/etc/os-release').read_text().splitlines() if '=' in line)
        with Path('/usr/share/distro-info/ubuntu.csv').open() as source:
            row = next(r for r in csv.DictReader(source) if r['series'] == release.get('VERSION_CODENAME', '').strip('"'))
        out['standardSupportEnds'] = row['eol']
    except (OSError, KeyError, StopIteration):
        out['standardSupportEnds'] = None
    try:
        out['packages'] = subprocess.check_output(
            ['dpkg-query', '-W', '-f=${Package} ${Version}\n', 'nvidia-driver-*', 'nvidia-container-toolkit', 'dnsmasq', 'restic'],
            text=True, stderr=subprocess.DEVNULL, timeout=5).splitlines()
    except subprocess.SubprocessError:
        out['packages'] = []
    return out


if __name__ == '__main__':
    path = Path('/var/lib/nail-soup-observer/security.json')
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(observe()))
    tmp.chmod(0o644)
    tmp.replace(path)
