"""Root-only pre-upgrade SQLite snapshot; encrypted restic backup and scratch restore.

No secrets are emitted. Never changes the live datastore or prunes recovery copies.
"""
import datetime as dt
import hmac
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile


def main():
    os.umask(0o077)
    mount=Path('/srv/nail-soup-backup')
    expected=Path('/etc/nail-soup-backup/uuid').read_text().strip()
    actual=subprocess.check_output(['findmnt','-rn','-o','UUID','--mountpoint',str(mount)],text=True).strip()
    if not mount.is_mount() or actual!=expected:
        raise SystemExit('Configured backup filesystem is not mounted; no upgrade permitted.')
    version=subprocess.check_output(['/usr/local/bin/k3s','--version'],text=True).splitlines()[0].split()[2]
    env={**os.environ,'RESTIC_REPOSITORY':str(mount/'restic'),
         'RESTIC_PASSWORD_FILE':'/etc/nail-soup-backup/restic-password'}
    base=Path('/run/nail-soup-maintenance')
    base.mkdir(mode=0o700,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as directory:
        stage=Path(directory)
        bundle=stage/'k3s';(bundle/'server/db').mkdir(parents=True,mode=0o700)
        source=Path('/var/lib/rancher/k3s/server')
        shutil.copy2(source/'token',bundle/'server/token')
        shutil.copytree('/etc/rancher/k3s',bundle/'config')
        shutil.copy2('/usr/local/bin/k3s',bundle/'binary')
        with sqlite3.connect('file:'+str(source/'db/state.db')+'?mode=ro',uri=True) as db:
            with sqlite3.connect(bundle/'server/db/state.db') as destination:
                db.backup(destination)
                assert destination.execute('PRAGMA quick_check').fetchone()==('ok',)
        tag='pre-upgrade-'+version
        result=subprocess.run(['restic','backup','--json','--tag',tag,'k3s'],cwd=stage,env=env,capture_output=True,text=True,check=True)
        summary=next(json.loads(line) for line in result.stdout.splitlines() if json.loads(line).get('message_type')=='summary')
        snapshot=summary['snapshot_id']
        restored=stage/'restore'
        subprocess.run(['restic','restore',snapshot,'--target',str(restored)],env=env,check=True,capture_output=True)
        matches=list(restored.rglob('server/db/state.db'))
        assert len(matches)==1, 'Expected one restored SQLite database'
        recovered=matches[0].parents[2]
        with sqlite3.connect('file:'+str(matches[0])+'?mode=ro',uri=True) as db:
            assert db.execute('PRAGMA quick_check').fetchone()==('ok',)
        assert hmac.compare_digest((recovered/'server/token').read_bytes(),(source/'token').read_bytes())
        assert (recovered/'binary').read_bytes()==Path('/usr/local/bin/k3s').read_bytes()
        assert all((recovered/'config'/p.relative_to(bundle/'config')).read_bytes()==p.read_bytes()
                   for p in (bundle/'config').rglob('*') if p.is_file())
        receipt={'verifiedAt':dt.datetime.now(dt.timezone.utc).isoformat(),'version':version,
                 'snapshotId':snapshot,'datastoreIntegrity':True,'matchingToken':True,
                 'binaryRestored':True,'configurationRestored':True,'scope':'Scratch restore, not a booted isolated cluster'}
        records=Path('/var/lib/nail-soup-maintenance');records.mkdir(mode=0o700,exist_ok=True)
        (records/(tag+'.json')).write_text(json.dumps(receipt,indent=2)+'\n')
        print(json.dumps(receipt))


if __name__=='__main__':main()
