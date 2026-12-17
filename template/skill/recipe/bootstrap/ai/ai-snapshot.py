"""Consistent AI database snapshots before the existing encrypted backup job."""
import datetime, fcntl, json, os, pathlib, sqlite3, subprocess

os.umask(0o077)
lock = open('/run/home-ai-snapshot.lock', 'w')
fcntl.flock(lock, fcntl.LOCK_EX)
def kubectl(*args, **kwargs):
    return subprocess.run(['k3s', 'kubectl', *args], check=True, **kwargs)
claim = json.loads(kubectl('-n', 'home-ai', 'get', 'pvc', 'open-webui', '-o', 'json', capture_output=True).stdout)
pv = json.loads(kubectl('get', 'pv', claim['spec']['volumeName'], '-o', 'json', capture_output=True).stdout)
assert pv['spec']['claimRef']['namespace'] == 'home-ai'
assert pv['spec']['claimRef']['name'] == 'open-webui'
volume = pv['spec'].get('local') or pv['spec'].get('hostPath')
assert volume and 'path' in volume
data = pathlib.Path(volume['path']).resolve()
assert data.parent == pathlib.Path('/var/lib/rancher/k3s/storage') and data.name.startswith('pvc-')
assert (data / 'webui.db').is_file()
snapshots = data / 'consistent-backups'
snapshots.mkdir(mode=0o700, exist_ok=True)
dump = snapshots / 'litellm.dump.partial'
with dump.open('wb') as stream:
    kubectl('-n', 'home-ai', 'exec', 'deployment/postgres', '--',
            'pg_dump', '-U', 'litellm', '-d', 'litellm', '-Fc', stdout=stream, timeout=120)
with dump.open('rb') as stream:
    kubectl('-n', 'home-ai', 'exec', '-i', 'deployment/postgres', '--',
            'pg_restore', '--list', stdin=stream, stdout=subprocess.DEVNULL, timeout=30)
dump.replace(snapshots / 'litellm.dump')
temporary = snapshots / 'webui.db.partial'
with sqlite3.connect('file:' + str(data / 'webui.db') + '?mode=ro', uri=True) as source:
    with sqlite3.connect(temporary) as target:
        source.backup(target)
        assert target.execute('PRAGMA quick_check').fetchone()[0] == 'ok'
temporary.replace(snapshots / 'webui.db')
(snapshots / 'last-success.json').write_text(json.dumps({
    'completedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'postgres': 'pg_dump custom archive; pg_restore --list validated',
    'webui': 'SQLite online backup; quick_check passed'}, indent=2) + '\n')
directory = pathlib.Path('/etc/nail-soup-backup/workloads.d')
directory.mkdir(mode=0o700, parents=True, exist_ok=True)
(directory / 'home-ai.path').write_text(str(data) + '\n')
print('AI database snapshots and encrypted volume backup registration verified.')
