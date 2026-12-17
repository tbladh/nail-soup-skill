import importlib.util
import json
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('publish_catalog', Path(__file__).resolve().parents[1] / 'tools/publish-catalog.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class CataloguePublicationTests(unittest.TestCase):
    def test_unreviewed_additional_source_is_rejected(self):
        existing = {'metadata': {'resourceVersion': '123'}, 'data': {'configs.json': json.dumps({'files': []})}}
        with self.assertRaises(ValueError):
            module.build(existing, ('.local/private.json',))
    def test_patch_preserves_unrelated_deployed_code_and_source(self):
        unrelated = {'path': 'unrelated.py', 'content': 'deployed source', 'sha256': 'existing'}
        existing = {'metadata': {'resourceVersion': '123'}, 'data': {
            'server.py': 'deployed-code', 'catalog.json': '[]',
            'configs.json': json.dumps({'files': [unrelated]})}}
        patch = module.build(existing)
        self.assertEqual(patch[0], {'op': 'test', 'path': '/metadata/resourceVersion', 'value': '123'})
        self.assertEqual({p['path'] for p in patch[1:]}, {'/data/catalog.json', '/data/configs.json'})
        configs = json.loads(patch[2]['value'])
        self.assertEqual(configs['files'][0], unrelated)
        self.assertEqual(existing['data']['server.py'], 'deployed-code')
        self.assertIn('kiwix', {row['id'] for row in json.loads(patch[1]['value'])})
