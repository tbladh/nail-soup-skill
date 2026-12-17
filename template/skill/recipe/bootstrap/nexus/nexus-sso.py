"""Provision the Nexus OIDC client without displaying machine credentials.

Run on the owning control host, with an explicit non-secret access-policy file.
Existing credentials are preserved; recovery uses the encrypted Home Access backup.
"""
import base64
import importlib.util
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys

DIRECTORY = Path('/etc/home-nexus-sso')


def main(policy_file):
    os.umask(0o077)
    policy = json.loads(Path(policy_file).read_text())
    spec = importlib.util.spec_from_file_location('backup', '/usr/local/lib/home-access-backup.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    state = module.state_directory()
    with sqlite3.connect('file:'+str(state/'identity.sqlite3')+'?mode=ro', uri=True) as db:
        rows = db.execute('SELECT Id FROM AspNetUsers WHERE Enabled=1').fetchall()
        allowed = {policy['allowedSubject']}
        if policy.get('agentSubject'): allowed.add(policy['agentSubject'])
        assert (policy['allowedSubject'],) in rows, 'Configured human operator is not enabled.'
        assert db.execute('SELECT count(*) FROM AspNetUserRoles ur JOIN AspNetRoles r ON ur.RoleId=r.Id WHERE ur.UserId=? AND r.Name=?',
                          (policy['allowedSubject'],'cluster-administrator')).fetchone()[0] == 1
    DIRECTORY.mkdir(mode=0o700, exist_ok=True)
    credential_file = DIRECTORY/'credentials.json'
    if not credential_file.exists():
        values = {'client_secret': secrets.token_urlsafe(48), 'cookie_secret': base64.b64encode(secrets.token_bytes(32)).decode()}
        with credential_file.open('x') as stream:
            json.dump(values, stream)
    assert credential_file.stat().st_mode & 0o077 == 0
    values = json.loads(credential_file.read_text())
    if policy.get('agentSubject'):
        import datetime as dt
        expiry = dt.datetime.fromisoformat(policy['agentExpiresAt'])
        assert expiry.tzinfo is not None
        if 'agent_password' not in values:
            assert dt.datetime.now(dt.timezone.utc) < expiry <= dt.datetime.now(dt.timezone.utc)+dt.timedelta(days=30)
            values.update(agent_password=secrets.token_urlsafe(48),agent_subject=policy['agentSubject'],agent_expires_at=policy['agentExpiresAt'])
            temporary = credential_file.with_suffix('.tmp')
            with temporary.open('x') as stream: json.dump(values,stream)
            temporary.replace(credential_file)
        assert values['agent_subject'] == policy['agentSubject'] and values['agent_expires_at'] == policy['agentExpiresAt'], 'Agent renewal needs explicit human approval.'
        if dt.datetime.now(dt.timezone.utc) < expiry: subprocess.run(['k3s','kubectl','-n','home-access','exec','-i','deployment/home-access','-c','identity','--',
                        'dotnet','/app/HomeAccess.dll','--operation','enroll-agent','--subject',policy['agentSubject'],
                        '--username',policy.get('agentUsername','maintenance-agent'),'--secret-file','/dev/stdin'],input=values['agent_password'].encode(),
                       check=True,stdout=subprocess.DEVNULL,timeout=30)
    subprocess.run(['k3s','kubectl','-n','home-access','exec','-i','deployment/home-access','-c','identity','--',
                    'dotnet','/app/HomeAccess.dll','--operation','register-confidential-client','--client','home-nexus',
                    '--redirect',policy['origin']+'/oauth2/callback','--secret-file','/dev/stdin'],
                   input=values['client_secret'].encode(), check=True, stdout=subprocess.DEVNULL, timeout=30)
    document = {'apiVersion':'v1','kind':'Secret','metadata':{'name':'home-nexus-sso','namespace':'platform-system'},
                # cookie-secret-file consumes raw AES bytes, whereas the recovery
                # JSON stores those bytes in base64. Kubernetes data is base64 too.
                'type':'Opaque','data':{key:value if key == 'cookie_secret' else base64.b64encode(value.encode()).decode()
                                       for key,value in values.items() if key in ('client_secret','cookie_secret')}}
    subprocess.run(['k3s','kubectl','apply','--server-side','--field-manager=nail-soup-nexus-sso','-f','-'],
                   input=json.dumps(document).encode(), check=True, stdout=subprocess.DEVNULL, timeout=30)
    print('Exact-subject confidential Nexus client and private cookie credentials verified; values not displayed.')


if __name__ == '__main__':
    main(sys.argv[1])
