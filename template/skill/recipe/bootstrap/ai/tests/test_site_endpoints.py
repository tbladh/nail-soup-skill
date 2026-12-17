import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('site_endpoints', Path(__file__).resolve().parents[1] / 'site_endpoints.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class SiteEndpoints(unittest.TestCase):
    def test_selected_sites_and_legacy_default(self):
        self.assertEqual(m.endpoints({})['gateway'], 'https://llm.apps.home.arpa')
        for domain in ['apps.birch.test', 'apps.willow.home.arpa']:
            self.assertEqual(m.endpoints({'apps_domain': domain}),
                             {'gateway': 'https://llm.' + domain, 'chat': 'https://chat.' + domain})

    def test_invalid_domain_cannot_change_url_structure(self):
        for domain in ['a.test/path', 'a.test:443', 'user@a.test', 'a.test\n', '.a.test', '-a.test']:
            with self.subTest(domain=domain), self.assertRaises(ValueError):
                m.endpoints({'apps_domain': domain})
