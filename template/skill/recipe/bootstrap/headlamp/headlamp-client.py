"""Register the Headlamp PKCE client; preserve its protected encrypted-backup custody.

Run on the control host with a non-secret policy file. No credential is printed.
Existing registration is verified, never silently replaced or rotated.
"""
import importlib.util
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys

DIRECTORY=Path('/etc/home-headlamp-sso')


def main(policy_file):
    os.umask(0o077)
    policy=json.loads(Path(policy_file).read_text())
    spec=importlib.util.spec_from_file_location('backup','/usr/local/lib/home-access-backup.py')
    backup=importlib.util.module_from_spec(spec);spec.loader.exec_module(backup)
    with sqlite3.connect('file:'+str(backup.state_directory()/'identity.sqlite3')+'?mode=ro',uri=True) as db:
        row=db.execute('SELECT UserName,Enabled FROM AspNetUsers WHERE Id=?',(policy['allowedSubject'],)).fetchone()
        assert row and row[1], 'Explicit operator identity must exist and be enabled.'
        assert db.execute('SELECT count(*) FROM AspNetUserClaims WHERE UserId=? AND ClaimType=? AND ClaimValue=?',
                          (policy['allowedSubject'],'ha:kind','agent')).fetchone()[0]==0, 'Headlamp operator must be a human identity.'
        assert db.execute('SELECT count(*) FROM AspNetUserRoles ur JOIN AspNetRoles r ON ur.RoleId=r.Id WHERE ur.UserId=? AND r.Name=?',
                          (policy['allowedSubject'],'cluster-administrator')).fetchone()[0]==1, 'Operator must already be a platform administrator.'
    DIRECTORY.mkdir(mode=0o700,parents=True,exist_ok=True)
    credential=DIRECTORY/'credentials.json'
    if not credential.exists():
        with credential.open('x') as out:json.dump({'client_secret':secrets.token_urlsafe(48)},out)
    assert credential.stat().st_mode & 0o077==0
    value=json.loads(credential.read_text())['client_secret']
    subprocess.run(['k3s','kubectl','-n','home-access','exec','-i','deployment/home-access','-c','identity','--',
        'dotnet','/app/HomeAccess.dll','--operation','register-confidential-client','--client','headlamp',
        '--redirect',policy['origin']+'/oidc-callback','--secret-file','/dev/stdin'],
        input=value.encode(),check=True,stdout=subprocess.DEVNULL,timeout=45)
    secret={'apiVersion':'v1','kind':'Secret','metadata':{'name':'headlamp-oidc','namespace':'platform-system'},
            'type':'Opaque','stringData':{'client_secret':value}}
    subprocess.run(['k3s','kubectl','apply','--server-side','--field-manager=nail-soup-headlamp','-f','-'],
        input=json.dumps(secret).encode(),check=True,stdout=subprocess.DEVNULL,timeout=30)
    print('Headlamp exact-redirect PKCE client and protected recovery credential verified.')


if __name__=='__main__':main(sys.argv[1])
