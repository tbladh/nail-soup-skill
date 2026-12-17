"""Verify operator-repository ownership and recipe integrity without provisioning."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller_secrets as credentials
import service_access

spec = importlib.util.spec_from_file_location('init_site', Path(__file__).with_name('init-site.py'))
site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(site)


class SiteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='operator-site-test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.recipe = self.root / 'installed/recipe'
        self.recipe.mkdir(parents=True)
        for name, content in {'AGENTS.md': b'Site instructions\n', 'bootstrap/README.md': b'Runbook\n',
                              'apps/example/data.bin': bytes(range(256)), 'scripts/run.sh': b'#!/bin/sh\nexit 0\n'}.items():
            path = self.recipe / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        self.write_manifest()

    def write_manifest(self):
        files = {path.relative_to(self.recipe).as_posix(): {
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'executable': path.suffix == '.sh'
        } for path in self.recipe.rglob('*') if path.is_file() and path.name != 'recipe-manifest.json'}
        origin = dict(schema=1, product='nail-soup', files=files,
                      recipeSha256=hashlib.sha256(json.dumps(files, sort_keys=True, separators=(',', ':')).encode()).hexdigest())
        (self.recipe / 'recipe-manifest.json').write_text(json.dumps(origin), encoding='utf-8')

    def create(self, target=None):
        return site.create_site(self.recipe, target or self.root/'operator', 'test-site', 'apps.lab.test')

    def test_checklist_is_site_owned(self):
        self.create()
        checklist = (self.root/'operator'/'CHECKLIST.md').read_text(encoding='utf-8')
        for required in ('[ ] Grafana in Nexus', 'explicit operator approval', 'closure verified'):
            self.assertIn(required, checklist)
        self.assertNotIn('[x] Grafana', checklist)

    def test_same_name_and_origin_get_independent_tracked_credentials(self):
        first, second = self.root/'first', self.root/'second'
        keys = []
        for root in (first, second):
            self.create(root)
            tracked = subprocess.check_output(['git', '-C', str(root), 'show', ':site-identity.json'])
            self.assertEqual(json.loads(tracked), json.loads((root/'site-identity.json').read_bytes()))
            with patch.object(credentials, 'ROOT', root):
                names = {credentials.credential_service(name) for name in [*credentials.ITEMS, 'bootstrap-ssh']}
                names.add(service_access.service_key('test-site', 'https://auth.example.test', 'ai'))
                self.assertEqual(len(names), 6)
                self.assertTrue(all(name.startswith(credentials.credential_prefix()) for name in names))
                keys.append(names)
                with self.assertRaises(ValueError):
                    service_access.service_key('wrong-site', 'https://auth.example.test', 'ai')
        self.assertTrue(keys[0].isdisjoint(keys[1]))
        moved = first.rename(self.root/'moved')
        with patch.object(credentials, 'ROOT', moved):
            self.assertIn(credentials.credential_service('ca-signing'), keys[0])
            (moved/'site-identity.json').write_bytes((second/'site-identity.json').read_bytes())
            with self.assertRaises(ValueError):
                credentials.get_password('ca-signing')
            (moved/'site-identity.json').unlink()
            with self.assertRaises(ValueError):
                credentials.get_password('ca-signing')

    def test_managed_store_does_not_read_or_replace_another_site(self):
        from unittest.mock import Mock
        first, second = self.root/'first', self.root/'second'
        self.create(first)
        self.create(second)
        vault = Mock()
        values = {}
        vault.get_password.side_effect = lambda service, account: values.get((service, account))
        vault.set_password.side_effect = lambda service, account, value: values.update({(service, account): value})
        with patch.object(credentials, 'managed_keyring', return_value=vault), patch.dict(os.environ, WSL_DISTRO_NAME=''):
            for platform in ('win32', 'linux'):
                values.clear()
                with patch.object(sys, 'platform', platform):
                    with patch.object(credentials, 'ROOT', first):
                        credentials.set_password('backup', 'synthetic-first')
                    with patch.object(credentials, 'ROOT', second):
                        self.assertIsNone(credentials.get_password('backup'))
                        credentials.set_password('backup', 'synthetic-second', replace=True)
                    with patch.object(credentials, 'ROOT', first):
                        self.assertEqual(credentials.get_password('backup'), 'synthetic-first')

    def test_keychain_and_bridge_use_the_same_site_identity(self):
        self.create()
        root = self.root/'operator'
        with patch.object(credentials, 'ROOT', root):
            service = credentials.credential_service('ca-signing')
            identity = credentials.site_identity()
            with patch.object(credentials, 'site_identity', return_value=identity), \
                    patch.object(sys, 'platform', 'darwin'), patch.object(os, 'getuid', return_value=1, create=True), \
                    patch.object(subprocess, 'run') as run:
                run.return_value.returncode = 44
                self.assertIsNone(credentials.get_password('ca-signing'))
                self.assertIn(service, run.call_args.args[0])
            with patch.object(sys, 'platform', 'linux'), patch.dict(os.environ, WSL_DISTRO_NAME='test'), \
                    patch.object(credentials, 'windows_bridge') as bridge:
                bridge.return_value.returncode = 4
                self.assertIsNone(credentials.get_password('ca-signing'))
                bridge.assert_called_once_with('read', 'ca-signing', service)

    def test_independent_git_repo_binary_integrity_and_no_remote(self):
        digest = self.create()
        target = self.root/'operator'
        self.assertEqual((target/'apps/example/data.bin').read_bytes(), bytes(range(256)))
        self.assertTrue((target/'.git').is_dir())
        self.assertFalse((target/'.site-creation-incomplete').exists())
        self.assertEqual(json.loads((target/'.recipe-origin.json').read_text())['recipeSha256'], digest)
        self.assertEqual(subprocess.check_output(['git','-C',str(target),'remote'], text=True).strip(), '')
        self.assertNotEqual(subprocess.run(['git','-C',str(target),'rev-parse','--verify','HEAD'], capture_output=True).returncode, 0)
        for path in ('.local/private', '.operations/receipt', 'archive.secrets.age', 'machine.vhdx', 'id_ed25519'):
            self.assertEqual(subprocess.run(['git','-C',str(target),'check-ignore','--no-index',path], capture_output=True).returncode, 0, path)
        # Source/skill replacement cannot change operator files or erase its edits.
        (self.recipe/'apps/example/data.bin').write_bytes(b'upstream changed')
        (target/'SITE.md').write_text('operator choices\n')
        self.assertEqual((target/'apps/example/data.bin').read_bytes(), bytes(range(256)))
        with self.assertRaises(ValueError):
            self.create()
        self.assertEqual((target/'SITE.md').read_text(), 'operator choices\n')

    def test_tampered_recipe_fails_before_creating_destination(self):
        (self.recipe/'AGENTS.md').write_text('changed')
        with self.assertRaises(ValueError):
            self.create()
        self.assertFalse((self.root/'operator').exists())

    def test_manifest_escape_is_not_copied(self):
        origin = json.loads((self.recipe/'recipe-manifest.json').read_text())
        origin['files']['../outside'] = dict(sha256='0'*64, executable=False)
        origin['recipeSha256'] = hashlib.sha256(json.dumps(origin['files'], sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        (self.recipe/'recipe-manifest.json').write_text(json.dumps(origin))
        with self.assertRaises(ValueError):
            self.create()
        self.assertFalse((self.root/'operator').exists())

    def test_runtime_extra_files_are_not_included(self):
        # A local runtime addition after rendering must never hitchhike into a site.
        (self.recipe/'.local').mkdir()
        (self.recipe/'.local/private').write_text('synthetic secret')
        self.create()
        self.assertFalse((self.root/'operator/.local').exists())

    @unittest.skipIf(os.name=='nt','Windows symbolic links can require elevation')
    def test_symlink_to_outside_recipe_is_rejected(self):
        outside=self.root/'outside'
        outside.write_text('synthetic private data')
        (self.recipe/'linked').symlink_to(outside)
        self.write_manifest()
        with self.assertRaises(ValueError):
            self.create()
        self.assertFalse((self.root/'operator').exists())

    def test_reject_existing_empty_destination_and_installed_skill(self):
        target = self.root/'empty'
        target.mkdir()
        with self.assertRaises(ValueError):
            self.create(target)
        with self.assertRaises(ValueError):
            self.create(self.recipe.parent/'operator')


if __name__ == '__main__':
    unittest.main()
