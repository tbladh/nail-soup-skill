"""Prepare Grafana's existing-framework OIDC client and protected delivery copy.

Run as root on the selected control host. Policy and CA are non-secret inputs.
Never silently replace a registration, client secret or issuer binding.
"""
import argparse
import base64
import importlib.util
import json
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import ssl
import subprocess
import urllib.request
from urllib.parse import urlsplit
import uuid

import grafana_sso

DIRECTORY = Path('/etc/home-grafana-sso')


def command(argv, data=None):
    result = subprocess.run(argv, input=data, capture_output=True, timeout=60)
    if result.returncode:
        raise RuntimeError('Client preparation command failed; credentials and command output withheld.')
    return result.stdout


def prepare(policy_file, ca_file):
    assert os.geteuid() == 0
    os.umask(0o077)
    policy = grafana_sso.validate(json.loads(Path(policy_file).read_text()))
    ca = Path(ca_file).read_text()
    if 'PRIVATE KEY' in ca or len(ca) > 65536:
        raise ValueError('Use only the selected public issuer CA chain.')
    context = ssl.create_default_context(cadata=ca)
    observed = {item[4][0] for item in socket.getaddrinfo(
        urlsplit(policy['issuer']).hostname, 443, family=socket.AF_INET, type=socket.SOCK_STREAM)}
    if observed != set(policy['issuerAddresses']):
        raise ValueError('Issuer DNS and the explicitly selected ingress addresses differ.')
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(),
                                        urllib.request.HTTPSHandler(context=context))
    with opener.open(policy['issuer']+'/.well-known/openid-configuration', timeout=15) as response:
        discovery = json.load(response)
    if discovery.get('issuer') != policy['issuer']+'/':
        raise ValueError('Canonical issuer differs from the selected identity service.')
    for key, path in [('authorization_endpoint', '/connect/authorize'), ('token_endpoint', '/connect/token'),
                      ('userinfo_endpoint', '/connect/userinfo'), ('jwks_uri', '/.well-known/jwks')]:
        if discovery.get(key) != policy['issuer']+path:
            raise ValueError('An identity endpoint differs from the supported client contract.')
    if 'RS256' not in discovery.get('id_token_signing_alg_values_supported', []):
        raise ValueError('Review the changed identity signing-algorithm contract.')
    spec = importlib.util.spec_from_file_location('backup', '/usr/local/lib/home-access-backup.py')
    backup = importlib.util.module_from_spec(spec);spec.loader.exec_module(backup)
    identity = json.loads(command(['k3s', 'kubectl', '-n', 'home-access', 'get', 'deployment', 'home-access', '-o', 'json']))
    identity_environment = {item['name']: item.get('value')
                            for item in identity['spec']['template']['spec']['containers'][0].get('env', [])}
    legacy_agent = identity_environment.get('HomeAccess__AgentSubject')
    with sqlite3.connect('file:'+str(backup.state_directory()/'identity.sqlite3')+'?mode=ro', uri=True) as db:
        existing = db.execute('SELECT count(*) FROM OpenIddictApplications WHERE ClientId=?', (policy['clientId'],)).fetchone()[0]
        for user in policy['users']:
            row = db.execute('SELECT AccountKind FROM AspNetUsers WHERE Id=?', (user['subject'],)).fetchone()
            marked_agent = db.execute('SELECT count(*) FROM AspNetUserClaims WHERE UserId=? AND ClaimType=? AND ClaimValue=?',
                                     (user['subject'], 'ha:kind', 'agent')).fetchone()[0]
            if not row or row[0] != 'human' or marked_agent or user['subject'] == legacy_agent:
                raise ValueError('Application admission requires an existing explicit human identity.')
    if DIRECTORY.is_symlink():
        raise ValueError('The protected client directory must not be a symlink.')
    DIRECTORY.mkdir(mode=0o700, parents=True, exist_ok=True)
    if DIRECTORY.stat().st_uid != 0 or DIRECTORY.stat().st_mode & 0o077:
        raise ValueError('The client directory must be root-only.')
    credential = DIRECTORY/'credentials.json'
    binding = {key: policy[key] for key in ('issuer', 'origin', 'clientId')}
    if not credential.exists():
        if existing:
            raise ValueError('Restore the existing client delivery credential; do not generate a replacement.')
        with credential.open('x') as stream:
            json.dump(dict(binding, schema=1, client_secret=secrets.token_urlsafe(48)), stream)
    if credential.is_symlink() or credential.stat().st_uid != 0 or credential.stat().st_mode & 0o077:
        raise ValueError('The client credential must be a root-only regular file.')
    saved = json.loads(credential.read_text())
    if any(saved.get(key) != value for key, value in binding.items()):
        raise ValueError('Changing an existing issuer/client/origin requires explicit identity reconciliation.')
    value = saved['client_secret']
    if not isinstance(value, str) or not 32 <= len(value) <= 128 or any(char.isspace() for char in value):
        raise ValueError('Invalid protected client credential format.')
    secret_name = 'grafana-oidc'
    raw = command(['k3s', 'kubectl', '-n', 'home-observability', 'get', 'secret', secret_name,
                   '--ignore-not-found', '-o', 'json'])
    if raw.strip():
        current = json.loads(raw)
        if (current['metadata'].get('annotations', {}).get('nail-soup/credential-owner') != 'grafana-sso'
                or base64.b64decode(current['data']['client_secret']).decode() != value):
            raise ValueError('Existing Kubernetes client delivery has another owner or value; inspect before reconciliation.')
    command(['k3s', 'kubectl', '-n', 'home-access', 'exec', '-i', 'deployment/home-access', '-c', 'identity', '--',
             'dotnet', '/app/HomeAccess.dll', '--operation', 'register-confidential-client',
             '--client', policy['clientId'], '--redirect', policy['origin']+'/login/generic_oauth',
             '--secret-file', '/dev/stdin'], value.encode())
    secret = {'apiVersion': 'v1', 'kind': 'Secret', 'metadata': {'name': secret_name, 'namespace': 'home-observability',
        'annotations': {'nail-soup/credential-owner': 'grafana-sso'}}, 'type': 'Opaque',
        'data': {'client_secret': base64.b64encode(value.encode()).decode()}}
    command(['k3s', 'kubectl', 'apply', '--server-side', '--field-manager=nail-soup-grafana-sso', '-f', '-'],
            json.dumps(secret).encode())
    version = command(['k3s', 'kubectl', '-n', 'home-observability', 'get', 'secret', secret_name,
                       '-o', 'jsonpath={.metadata.resourceVersion}']).decode()
    # Public trust only. Keep the delivery credential and applied policy separately.
    temporary = DIRECTORY/('ca-'+uuid.uuid4().hex+'.tmp')
    temporary.write_text(ca);temporary.replace(DIRECTORY/'ca.crt')
    (DIRECTORY/'prepared.json').write_text(json.dumps({'policy': policy, 'secretVersion': version,
                                                     'status': 'client prepared; application acceptance pending'}))
    print(json.dumps({'prepared': True, 'clientId': policy['clientId'], 'secretVersion': version,
                      'humanSubjects': len(policy['users']), 'secretOutput': False}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy', required=True, type=Path)
    parser.add_argument('--ca', required=True, type=Path)
    args = parser.parse_args()
    prepare(args.policy, args.ca)
