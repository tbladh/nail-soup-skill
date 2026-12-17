"""Installed identity must be reproducible and distinguish recipe from wrapper changes."""
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('render_skill',ROOT/'scripts/render_skill.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


class LaunchIdentity(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.repo=self.root/'source'
        (self.repo/'config').mkdir(parents=True)
        (self.repo/'config/defaults.env').write_text('PRODUCT_NAME=sample\nPRODUCT_TITLE="Sample"\nPRODUCT_VERSION=0.2.0-dev\n')
        (self.repo/'LICENSE').write_text('Synthetic licence')
        template=self.repo/'template/skill';(template/'recipe').mkdir(parents=True)
        (template/'SKILL.md').write_text('# __PRODUCT_TITLE__ · __PRODUCT_VERSION__\n',encoding='utf-8')
        (template/'recipe/asset.bin').write_bytes(bytes(range(256)))
        env=dict(os.environ)
        for name in ('PRODUCT_NAME','PRODUCT_TITLE','PRODUCT_VERSION'):env.pop(name,None)
        self.environ=patch.dict(os.environ,env,clear=True);self.environ.start();self.addCleanup(self.environ.stop)

    def render(self,label):
        folder=module.render(self.repo,self.root/label)
        return folder,json.loads((folder/'launch.json').read_text())

    def test_reproducible_version_and_binary_identity(self):
        folder,a=self.render('a')
        generated=self.repo/'template/skill/recipe/app/obj'
        generated.mkdir(parents=True)
        (generated/'cache').write_bytes(b'local build')
        other,b=self.render('b')
        self.assertFalse((other/'recipe/app/obj').exists())
        manifest=json.loads((other/'recipe/recipe-manifest.json').read_text())
        self.assertIn('LICENSE',manifest['files'])
        self.assertEqual(a,b);self.assertEqual(a['version'],'0.2.0-dev')
        self.assertIn('0.2.0-dev',(folder/'SKILL.md').read_text())
        self.assertEqual((folder/'recipe/asset.bin').read_bytes(),bytes(range(256)))

    def test_wrapper_change_and_recipe_change_have_distinct_identifiers(self):
        _,a=self.render('a')
        with (self.repo/'template/skill/SKILL.md').open('a') as output:output.write('More guidance.\n')
        _,b=self.render('b');self.assertEqual(a['recipeSha256'],b['recipeSha256']);self.assertNotEqual(a['installationSha256'],b['installationSha256'])
        (self.repo/'template/skill/recipe/asset.bin').write_bytes(b'changed recipe')
        _,c=self.render('c');self.assertNotEqual(b['recipeSha256'],c['recipeSha256'])

    def test_unsafe_version_rejected_before_output_created(self):
        for index,value in enumerate(('unknown version','0.1.0\nInjected','<script>')):
            with patch.dict(os.environ,PRODUCT_VERSION=value):
                with self.assertRaises(ValueError):module.render(self.repo,self.root/str(index))
            self.assertFalse((self.root/str(index)).exists())
