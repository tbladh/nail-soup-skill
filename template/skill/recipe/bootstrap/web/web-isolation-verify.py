"""Verify CA/Nexus isolation on the control plane; optionally exercise both rollouts.

Run through web-isolation-verify.yml. --redeploy deliberately restarts each
deployment once, serially. Uses no Secrets and deletes no resources or data.
Failure leaves any started rollout under Kubernetes control; inspect it before retry.
"""
import argparse
import datetime as dt
import json
import subprocess
import threading
import time
import urllib.request


def kube(*args):
    return subprocess.check_output(
        ['k3s', 'kubectl', '-n', 'platform-system', *args], timeout=240, text=True)


def get(kind, name):
    return json.loads(kube('get', kind, name, '-o', 'json'))


def pods(app):
    items = json.loads(kube('get', 'pods', '-l', 'app='+app, '-o', 'json'))['items']
    return sorted(p['metadata']['uid'] for p in items if not p['metadata'].get('deletionTimestamp'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--redeploy', action='store_true')
    args = parser.parse_args()
    ca = get('deployment', 'trust-downloads')
    nexus = get('deployment', 'home-nexus')
    ca_spec = ca['spec']['template']['spec']
    nx_spec = nexus['spec']['template']['spec']
    assert [c['name'] for c in ca_spec['containers']] == ['nginx']
    assert {c['name'] for c in nx_spec['containers']} == {'nginx', 'nexus', 'login'}
    assert not ca_spec.get('automountServiceAccountToken', True)
    assert ca_spec.get('serviceAccountName', 'default') == 'default'
    assert not any(v.get('projected') or v.get('hostPath') or v.get('persistentVolumeClaim') for v in ca_spec['volumes'])
    assert get('service', 'trust-downloads')['spec']['selector'] == {'app': 'trust-downloads'}
    assert get('service', 'home-portal')['spec']['selector'] == {'app': 'home-nexus'}
    assert not {'home.html', 'home.css', 'status.js', 'default.conf'} & get('configmap', 'ca-downloads').get('data', {}).keys()
    assert '8081' not in get('configmap', 'ca-downloads-config')['data']['default.conf']
    assert '8080' not in get('configmap', 'home-nexus-web')['data']['default.conf']
    urls = {
        'ca': 'http://'+get('service', 'trust-downloads')['spec']['clusterIP']+'/root-ca.cer',
        'nexus': 'http://'+get('service', 'home-portal')['spec']['clusterIP']+'/ping',
    }
    checks = {}
    for name, url in urls.items():
        with urllib.request.urlopen(url, timeout=5) as response:
            assert response.status == 200
    if args.redeploy:
        for target, other, observed in [('home-nexus', 'trust-downloads', 'ca'),
                                         ('trust-downloads', 'home-nexus', 'nexus')]:
            before_target, before_other = pods(target), pods(other)
            assert len(before_target) == len(before_other) == 1
            samples, failures = [], []
            target_samples = []
            stop = threading.Event()

            def probe():
                while not stop.is_set():
                    try:
                        with urllib.request.urlopen(urls[observed], timeout=3) as response:
                            assert response.status == 200
                        samples.append(time.monotonic())
                        target_url = urls['nexus' if target == 'home-nexus' else 'ca']
                        with urllib.request.urlopen(target_url, timeout=3) as response:
                            assert response.status == 200
                        target_samples.append(time.monotonic())
                    except Exception as error:
                        failures.append(type(error).__name__)
                    stop.wait(0.5)

            thread = threading.Thread(target=probe, daemon=True)
            thread.start()
            try:
                kube('rollout', 'restart', 'deployment/'+target)
                kube('rollout', 'status', 'deployment/'+target, '--timeout=180s')
                # Ensure at least a full extra sampling interval after readiness.
                time.sleep(1)
            finally:
                stop.set()
                thread.join(timeout=5)
            after_target, after_other = pods(target), pods(other)
            assert before_target != after_target, 'Target pod was not replaced'
            assert before_other == after_other, 'Unrelated application pod changed'
            assert samples and target_samples and not failures, 'Unrelated service probe failed: '+str(failures)
            checks[target] = {'targetPodReplaced': True, 'otherPodUnchanged': True,
                              'otherServiceSuccessfulProbes': len(samples),
                              'targetServiceSuccessfulProbes': len(target_samples), 'failures': failures}
    print(json.dumps({'verifiedAt': dt.datetime.now(dt.timezone.utc).isoformat(),
                      'deploymentIsolation': 'passed', 'redeployments': checks,
                      'limits': 'Internal service probes at 0.5s intervals, not a physical-node failover test.'}))


if __name__ == '__main__':
    main()
