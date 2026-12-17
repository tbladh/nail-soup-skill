"""Check applied provider/credential pickup and reconcile existing Grafana sessions.

Uses the existing native emergency credential inside the owning control host.
It does not certify a browser OIDC round trip; that acceptance remains separate.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import urllib.error
import urllib.parse
import urllib.request

import grafana_sso
from grafana_defaults import ensure_home

DIRECTORY = Path('/etc/home-grafana-sso')


def reconcile(api, affected):
    """Revoke only exact previously admitted external identities."""
    revoked = 0
    for subject in affected:
        try:
            user = api('/api/users/lookup?'+urllib.parse.urlencode({'loginOrEmail': subject}))
        except urllib.error.HTTPError as error:
            if error.code == 404:
                continue
            raise
        if user.get('login') != subject or user.get('isGrafanaAdmin'):
            raise ValueError('Refuse to revoke an unexpected local/global administrator account.')
        api('/api/admin/users/'+str(int(user['id']))+'/logout', {}, 'POST')
        revoked += 1
    return revoked


def kube(*args, data=None):
    result = subprocess.run(['k3s', 'kubectl', '-n', 'home-observability', *args],
                            input=data, capture_output=True, timeout=300)
    if result.returncode:
        raise RuntimeError('Grafana management operation failed; output withheld.')
    return result.stdout


def check(policy_file):
    assert os.geteuid() == 0
    os.umask(0o077)
    policy = grafana_sso.validate(json.loads(Path(policy_file).read_text()))
    previous_file = DIRECTORY/'applied-policy.json'
    previous = grafana_sso.validate(json.loads(previous_file.read_text())) if previous_file.exists() else None
    old_roles = {user['subject']: user['role'] for user in previous['users']} if previous else {}
    new_roles = {user['subject']: user['role'] for user in policy['users']}
    affected = [subject for subject, role in old_roles.items() if new_roles.get(subject) != role]
    try:
        deployment = json.loads(kube('get', 'deployment', 'grafana', '-o', 'json'))
        desired = hashlib.sha256(json.dumps(policy, sort_keys=True).encode()).hexdigest()
        annotations = deployment['spec']['template']['metadata']['annotations']
        if annotations.get('checksum/grafana-sso-policy') != desired:
            raise ValueError('The running deployment does not carry the selected policy.')
        version = kube('get', 'secret', 'grafana-oidc', '-o', 'jsonpath={.metadata.resourceVersion}').decode()
        if annotations.get('nail-soup/grafana-oidc-secret-version') != version:
            raise ValueError('The deployment has not picked up the current client delivery version.')
        if deployment.get('status', {}).get('readyReplicas') != 1:
            raise ValueError('Grafana is not ready.')
        path = Path('/etc/nail-soup-observability/credentials.json')
        if path.is_symlink() or path.stat().st_mode & 0o077:
            raise ValueError('Native recovery credentials must remain protected.')
        credentials = json.loads(path.read_text())
        service = json.loads(kube('get', 'service', 'grafana', '-o', 'json'))
        if service['spec']['selector'] != {'app': 'grafana'}:
            raise ValueError('Unexpected management service selector.')
        base = 'http://'+service['spec']['clusterIP']+':3000'
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *args, **kwargs):
                return None
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        def api(path, body=None, method=None, anonymous=False):
            headers = {'Content-Type': 'application/json'}
            if not anonymous:
                headers['Authorization'] = 'Basic '+base64.b64encode(('admin:'+credentials['admin_password']).encode()).decode()
            request = urllib.request.Request(base+path, data=None if body is None else json.dumps(body).encode(),
                                             headers=headers, method=method)
            with opener.open(request, timeout=20) as response:
                return json.load(response)
        emergency = api('/api/user')
        if emergency.get('login') != 'admin' or emergency.get('isGrafanaAdmin') is not True:
            raise ValueError('Independent native administrator verification failed.')
        try:
            api('/api/datasources', anonymous=True)
            raise ValueError('Anonymous telemetry access was accepted.')
        except urllib.error.HTTPError as error:
            if error.code != 401:
                raise
        providers = api('/api/frontend/settings').get('oauth', {})
        if providers.get('generic_oauth', {}).get('name') != 'Home Access':
            raise ValueError('The configured Home Access provider is not active.')
        revoked = reconcile(api, affected)
        home_dashboard = ensure_home(api)
        # Never conflate applied configuration with actual OIDC/browser acceptance.
        temporary = DIRECTORY/'applied-policy.tmp'
        temporary.write_text(json.dumps(policy, indent=2)+'\n');temporary.replace(previous_file)
        report = {'configurationApplied': True, 'nativeRecoveryVerified': True, 'anonymousQueriesDenied': True,
                  'affectedUsersLoggedOut': revoked, 'secretVersionPickedUp': version,
                  'homeDashboard': home_dashboard,
                  'functionalSsoAcceptance': 'pending real protocol/browser checks', 'secretOutput': False}
        if kube('get', 'ingress', 'grafana', '--ignore-not-found', '-o', 'name').strip():
            kube('annotate', 'ingress', 'grafana', '--overwrite',
                 'nail-soup/description=Home Access sign-in. Dashboards, Explore, logs, metrics and traces; explicitly admitted human roles. Independent native recovery.')
        (DIRECTORY/'application-status.json').write_text(json.dumps(report, indent=2)+'\n')
        print(json.dumps(report))
    except Exception:
        if affected:
            # Do not keep stale authority available after an incomplete policy revocation.
            kube('scale', 'deployment/grafana', '--replicas=0')
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy', type=Path, required=True)
    check(parser.parse_args().policy)
