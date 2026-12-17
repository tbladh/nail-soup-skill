"""Render the network boundary independently from runtime Identity activation."""
import json
from pathlib import Path
import unittest
try:
    import jinja2
except ImportError:
    jinja2=None


@unittest.skipIf(jinja2 is None,'Run template checks with the controller Jinja dependency installed')
class IngressPolicy(unittest.TestCase):
    def render(self,**values):
        env=jinja2.Environment(undefined=jinja2.StrictUndefined)
        env.filters['to_json']=json.dumps
        template=(Path(__file__).resolve().parents[1]/'deploy/enrollment-ingress.yaml.j2').read_text()
        return env.from_string(template).render(home_access_host='auth.apps.example.test',
            home_access_operator_networks=['192.0.2.4/32'],**values)

    def test_controlled_identity_activation_retains_operator_middleware(self):
        for enabled in (False,True):
            result=self.render(home_access_identity_enabled=enabled,home_access_operator_only=True)
            self.assertIn('router.middlewares: home-access-enrollment-operator-only@kubernetescrd',result)
            self.assertIn('nail-soup/probe-access: network-restricted',result)
            self.assertIn('192.0.2.4/32',result)
        self.assertNotIn('Vault and agent operations are unavailable',result)

    def test_existing_stage_defaults_are_preserved(self):
        self.assertIn('router.middlewares:',self.render())
        self.assertNotIn('router.middlewares:',self.render(home_access_identity_enabled=True))
        self.assertIn('shared vault',self.render(home_access_identity_enabled=True))
