"""The public source explorer must not publish ignored operational repositories."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('nexus_content', Path(__file__).resolve().parents[1] / 'tools' / 'build-content.py')
content = importlib.util.module_from_spec(spec)
spec.loader.exec_module(content)


class PublicationBoundary(unittest.TestCase):
    def test_explicit_allowlist_cannot_publish_operational_or_controller_material(self):
        for name in ['.operations/sites/example/operations.md', '.local/example.txt',
                     '.git/config', '../outside.md', r'.operations\example.md']:
            with self.subTest(name=name), patch.object(content, 'FILES', {name: 'Accidental addition'}):
                with self.assertRaises(ValueError):
                    content.build()

    def test_nonhidden_alias_cannot_publish_operational_material(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            hidden = root / '.operations'
            hidden.mkdir()
            (hidden / 'example.md').write_text('Synthetic private operations record')
            try:
                (root / 'alias').symlink_to(hidden, target_is_directory=True)
            except OSError:
                self.skipTest('Directory symlink creation unavailable')
            with patch.object(content, 'ROOT', root), patch.object(content, 'FILES', {'alias/example.md': 'Alias'}):
                with self.assertRaises(ValueError):
                    content.build()
