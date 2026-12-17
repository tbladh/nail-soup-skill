import json
from pathlib import Path
import tempfile
import unittest

import catalog


class SiteCatalogue(unittest.TestCase):
    def test_sites_override_explanations_without_changing_resource_ownership(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'site.json'
            baseline = {item['id']: item for item in catalog.catalog(path)}
            self.assertEqual(baseline['dhcp']['name'], 'DHCP')
            for name in ('Example router A', 'Example router B'):
                path.write_text(json.dumps({'technologies': {'dhcp': {'name': name, 'role': 'Selected site router'}}}))
                items = {item['id']: item for item in catalog.catalog(path)}
                self.assertEqual(items['dhcp']['name'], name)
                self.assertEqual(items['dhcp']['config'], baseline['dhcp']['config'])
                self.assertEqual(items['k3s'], baseline['k3s'])

    def test_site_configuration_cannot_redirect_source_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'site.json'
            path.write_text(json.dumps({'technologies': {'dhcp': {'config': '.local/credentials.json'}}}))
            with self.assertRaises(ValueError):
                catalog.catalog(path)
