import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('observability_build', Path(__file__).resolve().parents[1] / 'observability-build.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class TelemetrySources(unittest.TestCase):
    def test_only_grafana_receives_its_credentials_in_full_and_component_releases(self):
        for component in (None, 'loki', 'mimir', 'tempo', 'grafana'):
            resources = module.build('synthetic-control', component=component, allowed_addresses=['192.0.2.10'],
                                     grafana_origin='https://metrics.example.test')['items']
            for deployment in (item for item in resources if item['kind'] == 'Deployment'):
                containers = deployment['spec']['template']['spec']['containers']
                for container in containers:
                    with self.subTest(component=component, recipient=container['name']):
                        if container['name'] == 'grafana':
                            self.assertEqual(container.get('envFrom'), [{'secretRef': {'name': 'grafana-access'}}])
                        else:
                            self.assertNotIn('envFrom', container)

    def test_independent_sites_only_admit_the_selected_sources(self):
        for node, addresses in [('site-a', ['192.0.2.10', '192.0.2.11']), ('site-b', ['198.51.100.10'])]:
            resources = module.build(node, allowed_addresses=addresses, grafana_origin='https://metrics.example.test')['items']
            policy = next(item for item in resources if item['kind'] == 'NetworkPolicy')
            peers = [peer['ipBlock']['cidr'] for rule in policy['spec']['ingress'] for peer in rule['from'] if 'ipBlock' in peer]
            self.assertEqual(set(peers), {address + '/32' for address in addresses})
            deployment = next(item for item in resources if item['kind'] == 'Deployment')
            self.assertEqual(deployment['spec']['template']['spec']['nodeSelector']['kubernetes.io/hostname'], node)

    def test_full_deployment_requires_explicit_sources(self):
        with self.assertRaises(ValueError):
            module.build('site-a', grafana_origin='https://metrics.example.test')
        with self.assertRaises(ValueError):
            module.build('site-a', allowed_addresses=['not-an-address'], grafana_origin='https://metrics.example.test')

    def test_grafana_requires_site_origin_and_defaults_to_same_origin_framing(self):
        for component in (None, 'grafana'):
            args = dict(component=component, allowed_addresses=['192.0.2.10'])
            with self.assertRaisesRegex(ValueError, 'Grafana HTTPS origin'):
                module.build('site-b', **args)
            items = module.build('site-b', grafana_origin='https://metrics.example.test', **args)['items']
            config = next(i['data']['config.yaml'] for i in items
                          if i['kind'] == 'ConfigMap' and i['metadata']['name'] == 'grafana')
            self.assertIn('root_url = https://metrics.example.test/', config.splitlines())
            self.assertIn("Content-Security-Policy = frame-ancestors 'self'", config.splitlines())
            self.assertNotIn('home.local', config)
            self.assertNotIn('home.arpa', config)

    def test_component_release_does_not_replace_shared_network_policy(self):
        resources = module.build('site-b', component='tempo')['items']
        self.assertTrue(resources)
        self.assertTrue(all(item['metadata']['name'] == 'tempo' for item in resources))
        self.assertNotIn('NetworkPolicy', {item['kind'] for item in resources})
