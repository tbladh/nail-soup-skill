"""Encrypted USB snapshots; online SQLite copies and quiesced LGTM volumes.

Each telemetry service pauses separately; finally always restores its prior replica
count. Collectors retain their local journals/WAL during this short window.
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
import signal
import sys

BASE=Path('/var/lib/nail-soup-review')
MOUNT=Path('/srv/nail-soup-backup')
RESUME=BASE/'paused-telemetry.json'


def command(argv,**kwargs):
    return subprocess.check_output(argv,timeout=kwargs.pop('timeout',300),**kwargs)


def kube(*args):
    return command(['k3s','kubectl','-n','home-observability',*args])


def volume(namespace,claim):
    pvc=json.loads(command(['k3s','kubectl','-n',namespace,'get','pvc',claim,'-o','json']))
    pv=json.loads(command(['k3s','kubectl','get','pv',pvc['spec']['volumeName'],'-o','json']))
    assert pv['spec']['claimRef']['name']==claim and pv['spec']['claimRef']['namespace']==namespace
    location=pv['spec'].get('local') or pv['spec'].get('hostPath')
    path=Path(location['path']).resolve()
    assert path.parent==Path('/var/lib/rancher/k3s/storage') and path.name.startswith('pvc-') and path.is_dir()
    return path


def online_copy(source,target):
    with sqlite3.connect('file:'+str(source)+'?mode=ro',uri=True) as db:
        with sqlite3.connect(target) as copy:
            db.backup(copy)
            assert copy.execute('PRAGMA integrity_check').fetchone()[0]=='ok'


def resume():
    if not RESUME.exists():return
    saved=json.loads(RESUME.read_text())
    assert saved['name'] in ('loki','mimir','tempo','grafana') and saved['replicas']==1
    kube('scale','deployment/'+saved['name'],'--replicas=1')
    kube('rollout','status','deployment/'+saved['name'],'--timeout=240s')
    RESUME.unlink()


def quiesced_snapshot(name, paths, tags):
    """Preserve one service's replica count even when its backup fails."""
    assert name in ('loki','mimir','tempo','grafana')
    deployment=json.loads(kube('get','deployment',name,'-o','json'))
    replicas=deployment['spec'].get('replicas',1)
    assert replicas in (0,1)
    try:
        if replicas:
            temporary=RESUME.with_suffix('.tmp')
            temporary.write_text(json.dumps({'name':name,'replicas':replicas}));temporary.replace(RESUME)
            kube('scale','deployment/'+name,'--replicas=0')
            kube('wait','--for=delete','pod','-l','app='+name,'--timeout=180s')
        argv=['restic','backup','--json']
        for tag in tags:argv.extend(['--tag',tag])
        raw=command(argv+['--',*[str(path) for path in paths]],timeout=1200)
        summaries=[json.loads(line) for line in raw.splitlines()
                   if json.loads(line).get('message_type')=='summary']
        assert len(summaries)==1
        return summaries[0]['snapshot_id']
    finally:
        if replicas:
            kube('scale','deployment/'+name,'--replicas='+str(replicas))
            kube('rollout','status','deployment/'+name,'--timeout=240s')
            RESUME.unlink(missing_ok=True)


def grafana_only():
    """Use the existing backup owner without pausing unrelated telemetry services."""
    os.umask(0o077)
    expected=Path('/etc/nail-soup-backup/uuid').read_text().strip()
    assert command(['findmnt','-rn','-o','UUID','--mountpoint',str(MOUNT)]).decode().strip()==expected
    os.environ.update(RESTIC_REPOSITORY=str(MOUNT/'restic'),RESTIC_PASSWORD_FILE='/etc/nail-soup-backup/restic-password')
    BASE.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (BASE/'backup.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if RESUME.exists():
            assert json.loads(RESUME.read_text())['name']=='grafana','Recover the interrupted sibling backup first.'
            resume()
        data=volume('home-observability','grafana')
        credentials=Path('/etc/nail-soup-observability')
        assert credentials.is_dir() and not credentials.is_symlink()
        stores=[credentials]
        sso=Path('/etc/home-grafana-sso')
        if sso.exists():
            assert sso.is_dir() and not sso.is_symlink()
            stores.append(sso)
        for store in stores:
            assert not any(path.is_symlink() for path in store.rglob('*'))
        with tempfile.TemporaryDirectory(prefix='grafana-release-',dir=BASE) as folder:
            stage=Path(folder)
            resources=[json.loads(kube('get',kind,'grafana','-o','json')) for kind in ('deployment','configmap')]
            (stage/'resources.json').write_text(json.dumps(resources))
            snapshot=quiesced_snapshot('grafana',[data,*stores,stage],['observability','grafana','grafana-release'])
            with tempfile.TemporaryDirectory(prefix='grafana-restore-',dir=BASE) as scratch:
                command(['restic','restore',snapshot,'--target',scratch],timeout=1200)
                restored=Path(scratch)
                with sqlite3.connect('file:'+str(restored/str(data).lstrip('/')/'grafana.db')+'?mode=ro',uri=True) as db:
                    assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
                for store in stores:
                    for path in store.rglob('*'):
                        if path.is_file():assert (restored/str(path).lstrip('/')).read_bytes()==path.read_bytes()
                assert json.loads((restored/str(stage).lstrip('/')/'resources.json').read_text())==resources
            receipt={'completedAt':dt.datetime.now(dt.timezone.utc).isoformat(),'snapshot':snapshot,
                     'component':'grafana','sqliteIntegrity':'passed','credentialAndConfigurationRestore':'passed',
                     'limitations':'Encrypted same-device scratch restore; not an offsite or booted disaster restore.'}
            target=BASE/'grafana-backup-status.json';temporary=target.with_suffix('.tmp')
            temporary.write_text(json.dumps(receipt));temporary.replace(target)
            print('Grafana-only encrypted state/credential/configuration backup and scratch restore passed; sibling services unchanged.')


def main():
    os.umask(0o077)
    uuid=Path('/etc/nail-soup-backup/uuid').read_text().strip()
    assert command(['findmnt','-rn','-o','UUID','--mountpoint',str(MOUNT)]).decode().strip()==uuid
    os.environ.update(RESTIC_REPOSITORY=str(MOUNT/'restic'),RESTIC_PASSWORD_FILE='/etc/nail-soup-backup/restic-password')
    BASE.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (BASE/'backup.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        resume()
        stage=BASE/'consistent-backup'
        stage.mkdir(mode=0o700,exist_ok=True)
        if (BASE/'history.sqlite3').exists():online_copy(BASE/'history.sqlite3',stage/'history.sqlite3')
        work=volume('platform-system','nexus-release-cache')
        online_copy(work/'worklist.sqlite3',stage/'worklist.sqlite3')
        for name in ('packet.json','review.json'):
            if (BASE/name).exists():shutil.copy2(BASE/name,stage/name)
        snapshots={};locations={}
        for name in ('loki','mimir','tempo','grafana'):
            data=volume('home-observability',name)
            locations[name]=data
            snapshots[name]=quiesced_snapshot(name,[data],['observability',name])
        raw=command(['restic','backup','--json','--tag','operations-evidence','--',str(stage),'/etc/nail-soup-review','/etc/nail-soup-observability','/var/log/nail-soup'],timeout=600)
        evidence=[json.loads(line) for line in raw.splitlines() if json.loads(line).get('message_type')=='summary'][-1]['snapshot_id']
        # Restore the actual encrypted snapshot into scratch, never over live files.
        with tempfile.TemporaryDirectory(prefix='restore-',dir=BASE) as scratch:
            command(['restic','restore',evidence,'--target',scratch,'--include',str(stage)],timeout=600)
            restored=Path(scratch)/str(stage).lstrip('/')
            for name in ('history.sqlite3','worklist.sqlite3'):
                with sqlite3.connect('file:'+str(restored/name)+'?mode=ro',uri=True) as db:
                    assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
            if (restored/'packet.json').exists():json.loads((restored/'packet.json').read_text())
            restored_counts={}
            for name,snapshot_id in snapshots.items():
                target=Path(scratch)/name
                command(['restic','restore',snapshot_id,'--target',str(target)],timeout=1200)
                data=target/str(locations[name]).lstrip('/')
                assert data.is_dir()
                restored_counts[name]=sum(p.is_file() for p in data.rglob('*'))
                if name=='grafana':
                    with sqlite3.connect('file:'+str(data/'grafana.db')+'?mode=ro',uri=True) as db:
                        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        receipt={'completedAt':dt.datetime.now(dt.timezone.utc).isoformat(),'telemetrySnapshots':snapshots,
                 'evidenceSnapshot':evidence,'sqliteScratchRestore':'history and worklist integrity_check passed',
                 'telemetryScratchRestore':restored_counts,'grafanaScratchRestore':'SQLite integrity_check passed',
                 'telemetryConsistency':'services stopped individually during snapshot; restarted and readiness verified',
                 'limitations':'Same USB device, not offsite. LGTM snapshots not booted in an isolated restore drill.'}
        target=BASE/'backup-status.json';tmp=target.with_suffix('.tmp');tmp.write_text(json.dumps(receipt));tmp.replace(target)
        public=Path('/var/lib/nail-soup-observer/operations-backup.json')
        tmp=public.with_suffix('.tmp');tmp.write_text(json.dumps(receipt));tmp.chmod(0o644);tmp.replace(public)
        print('Encrypted operations evidence and four quiesced telemetry snapshots completed; SQLite scratch restore verified.')


if __name__=='__main__':
    signal.signal(signal.SIGTERM,lambda *_:sys.exit(1))
    if sys.argv[1:]==['resume']:resume()
    elif sys.argv[1:]==['--component','grafana']:grafana_only()
    elif not sys.argv[1:]:main()
    else:raise SystemExit('Unknown backup operation')
