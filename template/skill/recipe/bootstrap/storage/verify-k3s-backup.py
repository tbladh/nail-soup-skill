"""Verify a Restic K3s snapshot in a private scratch directory without replacing live state.

Run as the owning backup operator. Inputs are a repository and protected password
file reference, never a password argument. No credential or restored file is printed.
"""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository',required=True)
    parser.add_argument('--password-file',required=True)
    args=parser.parse_args()
    os.umask(0o077)
    env=dict(os.environ,RESTIC_REPOSITORY=args.repository,RESTIC_PASSWORD_FILE=args.password_file)
    def restic(*argv):return subprocess.check_output(['restic',*argv],env=env,stderr=subprocess.PIPE,timeout=300)
    snapshots=json.loads(restic('snapshots','--json','--tag','k3s','--latest','1'))
    assert len(snapshots)==1,'A current K3s snapshot is required.'
    with tempfile.TemporaryDirectory(prefix='home-k3s-restore-') as scratch:
        restic('restore',snapshots[0]['id'],'--target',scratch)
        databases=list(Path(scratch).rglob('k3s/server/db/state.db'))
        assert len(databases)==1,'Expected exactly one K3s datastore.'
        with sqlite3.connect('file:'+str(databases[0])+'?mode=ro',uri=True) as db:
            assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        token=databases[0].parent.parent/'token'
        assert token.read_bytes() and token.read_bytes()==Path('/var/lib/rancher/k3s/server/token').read_bytes(), 'Matching server token required.'
    print('K3s snapshot scratch restore, SQLite integrity and matching server token verified; live state untouched.')


if __name__=='__main__':main()
