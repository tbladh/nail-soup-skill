import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('sso_builder', BASE / 'observability-build.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


class GrafanaSso(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='grafana-sso-ca-')
        folder = Path(cls.temp.name)
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'ed25519', '-nodes',
                        '-keyout', str(folder/'key.pem'), '-out', str(folder/'ca.crt'),
                        '-subj', '/CN=synthetic-sso-test', '-days', '1'],
                       check=True, capture_output=True)
        cls.ca = (folder/'ca.crt').read_text()
        cls.private_key = (folder/'key.pem').read_text()

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def policy(self, zone='alpha.test', address='192.0.2.10'):
        return {'schema': 1, 'origin': 'https://grafana.apps.'+zone,
                'issuer': 'https://auth.apps.'+zone, 'clientId': 'grafana',
                'issuerAddresses': [address], 'frameOrigins': ['https://home.apps.'+zone],
                'users': [{'subject': '11111111-1111-4111-8111-111111111111', 'role': 'Editor'}]}

    def render(self, policy=None, version='10', ca=None):
        policy = policy or self.policy()
        return builder.build('synthetic-control', component='grafana',
            grafana_origin=policy['origin'], frame_origins=policy['frameOrigins'],
            grafana_sso_policy=policy, grafana_sso_ca=self.ca if ca is None else ca,
            grafana_sso_secret_version=version)['items']

    def test_sites_keep_trust_egress_and_secret_references_with_the_grafana_unit(self):
        for zone, address in [('alpha.test', '192.0.2.10'), ('bravo.home.arpa', '198.51.100.10')]:
            docs = self.render(self.policy(zone, address))
            self.assertEqual({(d['kind'], d['metadata']['name']) for d in docs}, {
                ('ConfigMap', 'grafana'), ('Deployment', 'grafana'), ('Service', 'grafana'),
                ('ConfigMap', 'grafana-oidc-ca'), ('NetworkPolicy', 'grafana-identity-egress')})
            deployment = next(d for d in docs if d['kind'] == 'Deployment')
            container = deployment['spec']['template']['spec']['containers'][0]
            credential = next(e for e in container['env'] if e['name'] == 'GF_AUTH_GENERIC_OAUTH_CLIENT_SECRET')
            self.assertEqual(credential, {'name': credential['name'], 'valueFrom': {
                'secretKeyRef': {'name': 'grafana-oidc', 'key': 'client_secret'}}})
            policy = next(d for d in docs if d['kind'] == 'NetworkPolicy')['spec']
            self.assertEqual(policy['podSelector'], {'matchLabels': {'app': 'grafana'}})
            self.assertEqual(policy['egress'][0]['to'], [{'ipBlock': {'cidr': address+'/32'}}])
            self.assertEqual(policy['egress'][0]['ports'], [{'protocol': 'TCP', 'port': 443}])
            self.assertTrue(container['securityContext']['readOnlyRootFilesystem'])
            self.assertIn({'name': 'SSL_CERT_DIR', 'value': '/etc/ssl/certs:/etc/grafana/home-access-ca'}, container['env'])

    def test_new_credential_version_forces_a_pod_template_change(self):
        templates = [next(d for d in self.render(version=version) if d['kind'] == 'Deployment')['spec']['template']
                     for version in ('10', '11')]
        self.assertNotEqual(templates[0], templates[1])
        self.assertEqual(templates[0]['spec'], templates[1]['spec'])

    def test_rejects_untrusted_inputs_and_global_role_escalation(self):
        cases = []
        for field, value in [('issuer', 'http://auth.example.test'), ('origin', 'https://user:pass@host.test'),
                             ('issuerAddresses', ['0.0.0.0/0']), ('clientId', 'grafana\nInjected')]:
            policy = self.policy();policy[field] = value;cases.append(policy)
        for role in ('GrafanaAdmin', '', 'Editor\nInjected'):
            policy = self.policy();policy['users'][0]['role'] = role;cases.append(policy)
        policy = self.policy();policy['users'].append(copy.deepcopy(policy['users'][0]));cases.append(policy)
        policy = self.policy();policy['client_secret'] = 'must-not-be-rendered';cases.append(policy)
        for policy in cases:
            with self.subTest(policy=policy), self.assertRaises((ValueError, TypeError)):
                self.render(policy)
        for ca in (self.private_key, ''):
            with self.assertRaises(ValueError):self.render(ca=ca)
        with self.assertRaises(ValueError):self.render(version='11\nInjected')

    def test_policy_supplies_site_origins_and_rejects_conflicting_overrides(self):
        args = dict(component='grafana', grafana_sso_policy=self.policy(),
                    grafana_sso_ca=self.ca, grafana_sso_secret_version='10')
        self.assertEqual(builder.build('control', **args), builder.build(
            'control', grafana_origin=self.policy()['origin'], frame_origins=self.policy()['frameOrigins'], **args))
        for override in ({'grafana_origin':'https://other.example.test'}, {'frame_origins':[]}):
            with self.assertRaisesRegex(ValueError, 'must agree'):
                builder.build('control', **args, **override)

    def test_sibling_updates_cannot_adopt_or_remove_grafana_authentication(self):
        with self.assertRaises(ValueError):
            builder.build('synthetic-control', component='loki', grafana_sso_policy=self.policy())
        docs = builder.build('synthetic-control', component='tempo')['items']
        self.assertTrue(all(d['metadata']['name'] == 'tempo' for d in docs))
        self.assertNotIn('grafana-oidc', json.dumps(docs))


if __name__ == '__main__':
    unittest.main()
