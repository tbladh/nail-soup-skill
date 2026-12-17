"""Read-only enrollment acceptance on its owning control host; no credential reads.

Run with host administration through the verified controller. This checks setup
availability and retained logs/backup, not production SSO or metric/trace coverage.
"""
import datetime as dt
import json
from pathlib import Path
import subprocess
import urllib.parse
import urllib.request


def kube(namespace, *args):
    return json.loads(subprocess.check_output(['k3s', 'kubectl', '-n', namespace, *args, '-o', 'json'], timeout=30))


def main():
    deploy = kube('home-access', 'get', 'deployment', 'home-access')
    spec = deploy['spec']['template']['spec']
    assert deploy['status'].get('readyReplicas') == 1 and deploy['status']['observedGeneration'] == deploy['metadata']['generation']
    assert spec['automountServiceAccountToken'] is False
    assert spec['securityContext']['runAsUser'] == 1654
    container = spec['containers'][0]
    assert container['securityContext']['readOnlyRootFilesystem'] is True
    assert container['securityContext']['capabilities']['drop'] == ['ALL']
    env = {item['name']: item.get('value') for item in container['env']}
    assert env['HomeAccess__Stage'] == 'Enrollment'
    assert not kube('home-access', 'get', 'ingress')['items'], 'Verify ingress separately after account setup.'
    service = kube('home-access', 'get', 'service', 'home-access')
    request = urllib.request.Request('http://'+service['spec']['clusterIP']+'/health/ready',
                                     headers={'Host': urllib.parse.urlsplit(env['HomeAccess__PublicOrigin']).hostname})
    with urllib.request.urlopen(request, timeout=10) as response:
        ready = json.load(response)
    assert ready == {'status': 'enrollment-ready', 'productionSso': False}
    receipt = json.loads(Path('/var/lib/home-access-backup/status.json').read_text())
    assert receipt['image'] == container['image']
    assert receipt['sqliteIntegrity'] == receipt['isolatedKeySchemaVerification'] == 'passed'
    assert (dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(receipt['completedAt'])).total_seconds() < 7200
    loki = kube('home-observability', 'get', 'service', 'loki')['spec']['clusterIP']
    query = urllib.parse.urlencode({'query': '{job="containers",filename=~".*home-access_.*"}', 'limit': '100'})
    with urllib.request.urlopen('http://'+loki+':3100/loki/api/v1/query_range?'+query, timeout=20) as response:
        logs = json.load(response)
    count = sum(len(stream['values']) for stream in logs['data']['result'])
    assert count > 0, 'No retained Home Access container logs found in Loki.'
    print(json.dumps({'stage': 'restricted-enrollment', 'productionSso': False,
                      'readyReplicas': 1, 'encryptedRestore': 'passed', 'retainedLogEntries': count,
                      'metricsTraces': 'not qualified', 'ingress': 'absent'}))


if __name__ == '__main__':
    main()
