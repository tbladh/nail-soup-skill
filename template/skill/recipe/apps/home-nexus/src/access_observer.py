"""Local public-key fingerprints and configuration digests; never key values/comments."""
import base64
import datetime as dt
import hashlib
import json
from pathlib import Path
import pwd
import socket


def observe():
    keys, configs, errors = [], [], []
    for user in pwd.getpwall():
        path = Path(user.pw_dir) / '.ssh/authorized_keys'
        try:
            if not path.exists():
                continue
            for line in path.read_text().splitlines():
                parts = line.split()
                for i, part in enumerate(parts[:-1]):
                    if part.startswith(('ssh-', 'ecdsa-', 'sk-')):
                        blob = base64.b64decode(parts[i+1], validate=True)
                        fingerprint = 'SHA256:' + base64.b64encode(hashlib.sha256(blob).digest()).decode().rstrip('=')
                        keys.append({'account': user.pw_name, 'fingerprint': fingerprint,
                                     'type': part, 'optionsDigest': hashlib.sha256(' '.join(parts[:i]).encode()).hexdigest()})
                        break
        except (OSError, ValueError):
            errors.append('authorized_keys unreadable or malformed for '+user.pw_name)
    for path in [Path('/etc/sudoers'), *Path('/etc/sudoers.d').glob('*'),
                 Path('/etc/ssh/sshd_config'), *Path('/etc/ssh/sshd_config.d').glob('*.conf')]:
        if path.is_file():
            try:
                configs.append({'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
            except OSError:
                errors.append('configuration unreadable: '+str(path))
    return {'node': socket.gethostname(), 'observedAt': dt.datetime.now(dt.timezone.utc).isoformat(),
            'authorizedKeys': sorted(keys, key=lambda x:(x['account'], x['fingerprint'])),
            'configurationDigests': sorted(configs, key=lambda x:x['path']), 'errors': errors,
            'coverage': 'Local authorized_keys for all passwd accounts; SSH/sudo configuration digests. Does not cover external identity providers, session activity or complete revocation.'}


if __name__ == '__main__':
    path = Path('/var/lib/nail-soup-observer/access.json')
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(observe()))
    tmp.chmod(0o644)
    tmp.replace(path)
