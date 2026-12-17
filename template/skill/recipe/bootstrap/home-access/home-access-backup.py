"""Quiesced identity snapshot, encrypted Restic backup and isolated key/schema drill.

Run on the owning control host. Uses the already provisioned backup credential;
never reads or emits its value. This does not reopen a restored identity service.
"""
import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import uuid
import sys

BASE = Path('/var/lib/home-access-backup')
MOUNT = Path('/srv/nail-soup-backup')
CONFIG = Path('/etc/home-access-backup.json')
CLIENT_DIRECTORIES = (('/etc/home-nexus-sso', 'nexus-sso'),
                      ('/etc/home-headlamp-sso', 'headlamp-sso'),
                      ('/etc/home-grafana-sso', 'grafana-sso'))


def command(argv, timeout=300):
    return subprocess.check_output(argv, timeout=timeout)


def kube(*args):
    return command(['k3s', 'kubectl', '-n', 'home-access', *args])


def state_directory():
    claim = json.loads(kube('get', 'pvc', 'identity-state', '-o', 'json'))
    pv = json.loads(command(['k3s', 'kubectl', 'get', 'pv', claim['spec']['volumeName'], '-o', 'json']))
    ref = pv['spec']['claimRef']
    assert ref['namespace'] == 'home-access' and ref['name'] == 'identity-state' and ref['uid'] == claim['metadata']['uid']
    location = pv['spec'].get('local') or pv['spec'].get('hostPath')
    root = Path(location['path']).resolve()
    assert root.parent == Path('/var/lib/rancher/k3s/storage') and root.name.startswith('pvc-')
    state = root/'home-access'
    assert state.is_dir() and not state.is_symlink() and (state/'.home-access-state').is_file()
    assert not any(path.is_symlink() for path in state.rglob('*'))
    return state


def resume():
    marker = BASE/'paused'
    if marker.exists():
        kube('scale', 'deployment/home-access', '--replicas=1')
        kube('rollout', 'status', 'deployment/home-access', '--timeout=240s')
        marker.unlink()


def main():
    os.umask(0o077)
    config = json.loads(CONFIG.read_text())
    assert command(['findmnt', '-rn', '-o', 'UUID', '--mountpoint', str(MOUNT)]).decode().strip() == Path('/etc/nail-soup-backup/uuid').read_text().strip()
    os.environ.update(RESTIC_REPOSITORY=str(MOUNT/'restic'), RESTIC_PASSWORD_FILE='/etc/nail-soup-backup/restic-password')
    BASE.mkdir(mode=0o700, parents=True, exist_ok=True)
    (BASE/'cache').mkdir(mode=0o700, exist_ok=True)
    os.environ['RESTIC_CACHE_DIR'] = str(BASE/'cache')
    with (BASE/'backup.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        resume()
        state = state_directory()
        deployment = json.loads(kube('get', 'deployment', 'home-access', '-o', 'json'))
        assert deployment['spec']['replicas'] == 1
        image = deployment['spec']['template']['spec']['containers'][0]['image']
        assert image == config['image'] and '@sha256:' in image
        env = {item['name']:item.get('value') for item in deployment['spec']['template']['spec']['containers'][0]['env']}
        policy_env = []
        for key in ('HomeAccess__AgentSubject','HomeAccess__AgentExpiresAt'):
            if env.get(key): policy_env.extend(['--env',key+'='+env[key]])
        config = dict(config, agentSubject=env.get('HomeAccess__AgentSubject'),agentExpiresAt=env.get('HomeAccess__AgentExpiresAt'))
        # A persistent marker lets a subsequent run recover from interrupted backup.
        marker = BASE/'paused'
        marker.touch()
        with tempfile.TemporaryDirectory(prefix='snapshot-', dir=BASE) as temporary:
            stage = Path(temporary)/'identity'
            try:
                kube('scale', 'deployment/home-access', '--replicas=0')
                kube('wait', '--for=delete', 'pod', '-l', 'app=home-access', '--timeout=180s')
                shutil.copytree(state, stage/'home-access', ignore=shutil.ignore_patterns('identity.sqlite3*'))
                with sqlite3.connect('file:'+str(state/'identity.sqlite3')+'?mode=ro', uri=True) as db:
                    with sqlite3.connect(stage/'home-access/identity.sqlite3') as copy:
                        db.backup(copy)
                        assert copy.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
                (stage/'release.json').write_text(json.dumps(config))
                for source,name in CLIENT_DIRECTORIES:
                    if Path(source).is_dir():
                        assert not Path(source).is_symlink() and not any(p.is_symlink() for p in Path(source).rglob('*'))
                        shutil.copytree(source, stage/name)
                os.chown(stage, 1654, 1654)
                for path in [stage/'home-access', *(stage/'home-access').rglob('*')]:
                    os.chown(path, 1654, 1654)
                    path.chmod(0o700 if path.is_dir() else 0o600)
            finally:
                resume()
            raw = command(['restic', 'backup', '--json', '--tag', 'home-access', '--', str(stage)], timeout=900)
            snapshot = [entry['snapshot_id'] for line in raw.splitlines()
                        if (entry := json.loads(line)).get('message_type') == 'summary'][-1]
            with tempfile.TemporaryDirectory(prefix='restore-', dir=BASE) as scratch:
                command(['restic', 'restore', snapshot, '--target', scratch], timeout=900)
                restored = Path(scratch)/str(stage).lstrip('/')
                for _,name in CLIENT_DIRECTORIES:
                    if (stage/name).exists():
                        for path in (stage/name).rglob('*'):
                            if path.is_file():assert (restored/path.relative_to(stage)).read_bytes()==path.read_bytes()
                # Non-networked, unprivileged container; only restored state is mounted.
                command(['k3s', 'ctr', 'run', '--rm', '--read-only', '--user', '1654:1654',
                         *[item for capability in ('CHOWN', 'DAC_OVERRIDE', 'FSETID', 'FOWNER', 'MKNOD',
                            'NET_RAW', 'SETGID', 'SETUID', 'SETFCAP', 'SETPCAP', 'NET_BIND_SERVICE',
                            'SYS_CHROOT', 'KILL', 'AUDIT_WRITE') for item in ('--cap-drop', 'CAP_'+capability)],
                         '--memory-limit', '536870912', '--cpus', '1',
                         '--mount', f'type=bind,src={restored},dst=/state,options=rbind:rw',
                         '--env', 'HomeAccess__IdentityEnabled=true',
                         '--env', 'HomeAccess__DataDirectory=/state/home-access',
                         '--env', 'HomeAccess__PublicOrigin='+config['origin'],
                         '--env', 'DOTNET_EnableDiagnostics=0', *policy_env, image,
                         'home-access-restore-'+uuid.uuid4().hex, 'dotnet', '/app/HomeAccess.dll',
                         '--operation', 'verify-state'])
            receipt = {'completedAt': dt.datetime.now(dt.timezone.utc).isoformat(), 'snapshot': snapshot,
                       'image': image, 'sqliteIntegrity': 'passed', 'isolatedKeySchemaVerification': 'passed',
                       'limitations': 'Same USB, not offsite. Does not restore live authentication or reconcile revocations.'}
            target = BASE/'status.json'
            tmp = target.with_suffix('.tmp'); tmp.write_text(json.dumps(receipt)); tmp.replace(target)
            print('Home Access encrypted backup and isolated schema/session/signing-key verification passed.')


if __name__ == '__main__':
    if sys.argv[1:] == ['resume']:
        resume()
    elif not sys.argv[1:]:
        main()
    else:
        raise SystemExit('Unknown backup operation')
