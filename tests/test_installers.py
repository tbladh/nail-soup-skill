"""Exercise both installers in disposable homes with local HTTP archive fixtures."""
import functools
import http.server
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import threading
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {
    'codex': '.agents/skills', 'claude': '.claude/skills',
    'cursor': '.cursor/skills', 'kiro': '.kiro/skills',
    'cline': '.cline/skills', 'copilot': '.copilot/skills',
    'windsurf': '.codeium/windsurf/skills',
}


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Installers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        git_bash = Path('C:/Program Files/Git/bin/bash.exe')
        cls.bash = str(git_bash) if os.name == 'nt' and git_bash.exists() else shutil.which('bash')
        cls.powershell = shutil.which('pwsh') or shutil.which('powershell')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='nail-soup-test-')
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.repo = self.base / 'source'
        # Real installers and renderer; a small recipe fixture keeps target-matrix
        # checks independent of application build dependencies and bundle size.
        for name in ('install.sh', 'install.ps1', 'LICENSE', 'config/defaults.env', 'scripts/render_skill.py'):
            target = self.repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        template = self.repo / 'template/skill'
        template.mkdir(parents=True)
        (template / 'SKILL.md').write_text('---\nname: __PRODUCT_NAME__\ndescription: Install fixture\n---\n# __PRODUCT_TITLE__\n')
        (template / 'recipe').mkdir()
        (template / 'recipe/asset.bin').write_bytes(bytes(range(256)))
        self.home = self.base / 'home'
        self.env = os.environ.copy()
        for key in ('PRODUCT_NAME', 'PRODUCT_TITLE', 'PRODUCT_VERSION', 'NAIL_SOUP_REPO_ARCHIVE_URL'):
            self.env.pop(key, None)
        self.env['NAIL_SOUP_INSTALL_HOME'] = str(self.home)
        self.env['CODEX_HOME'] = str(self.base / 'legacy')

    def run_installer(self, shell, targets=(), yes=True, remote=False, extra=()):
        if shell == 'bash':
            flags = ['--' + t for t in targets] + (['--yes'] if yes else []) + list(extra)
            command = [self.bash, '-s', '--', *flags] if remote else [self.bash, str(self.repo / 'install.sh'), *flags]
        else:
            flags = ['-' + t for t in targets] + (['-Yes'] if yes else []) + list(extra)
            command = [self.powershell, '-NoProfile', '-NonInteractive']
            if remote:
                command += ['-Command', '& ([scriptblock]::Create([Console]::In.ReadToEnd())) ' + ' '.join(flags)]
            else:
                command += ['-ExecutionPolicy', 'Bypass', '-File', str(self.repo / 'install.ps1'), *flags]
        result = subprocess.run(command, cwd=self.base, env=self.env,
                                input=(self.repo / ('install.sh' if shell == 'bash' else 'install.ps1')).read_text() if remote else '',
                                text=True, capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def assert_targets(self, targets):
        for name, directory in TARGETS.items():
            folder = self.home / directory / 'nail-soup'
            self.assertEqual(folder.exists(), name in targets, str(folder))
            if name in targets:
                self.assertIn('name: nail-soup', (folder / 'SKILL.md').read_text())
                self.assertEqual((folder / 'recipe/asset.bin').read_bytes(), bytes(range(256)))
                launch=json.loads((folder/'launch.json').read_text())
                self.assertEqual(launch['product'],'nail-soup')
                self.assertTrue(launch['version'])
                self.assertEqual(len(launch['recipeSha256']),64)
                self.assertEqual(len(launch['installationSha256']),64)

    def check_matrix(self, shell):
        for name in TARGETS:
            with self.subTest(target=name):
                self.home = self.base / ('home-' + name)
                self.env['NAIL_SOUP_INSTALL_HOME'] = str(self.home)
                self.run_installer(shell, [name])
                self.assert_targets({name})
        self.home = self.base / 'home-default'
        self.env['NAIL_SOUP_INSTALL_HOME'] = str(self.home)
        self.run_installer(shell)
        self.assert_targets({'codex'})
        self.home = self.base / 'home-all'
        self.env['NAIL_SOUP_INSTALL_HOME'] = str(self.home)
        self.run_installer(shell, extra=['--all' if shell == 'bash' else '-All'])
        self.assert_targets(set(TARGETS) - {'copilot', 'windsurf'})
        stale = self.home / '.agents/skills/nail-soup/stale.txt'
        stale.write_text('preserve until replacement')
        self.assertIn('Skipped', self.run_installer(shell, ['codex'], yes=False))
        self.assertTrue(stale.exists())
        self.run_installer(shell, ['codex'])
        self.assertFalse(stale.exists())

    def check_remote(self, shell):
        archive = self.base / ('repo.tar.gz' if shell == 'bash' else 'repo.zip')
        if shell == 'bash':
            with tarfile.open(archive, 'w:gz') as stream:
                stream.add(self.repo, arcname='release')
        else:
            with zipfile.ZipFile(archive, 'w') as stream:
                for path in self.repo.rglob('*'):
                    if path.is_file():
                        stream.write(path, 'release/' + path.relative_to(self.repo).as_posix())
        handler = functools.partial(QuietHandler, directory=str(self.base))
        with http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            self.env['NAIL_SOUP_REPO_ARCHIVE_URL'] = f'http://127.0.0.1:{server.server_port}/{archive.name}'
            temp_root = self.base / 'temp'
            temp_root.mkdir()
            self.env.update(TMPDIR=str(temp_root), TMP=str(temp_root), TEMP=str(temp_root))
            try:
                self.run_installer(shell, ['codex'], remote=True)
                self.assert_targets({'codex'})
                self.assertEqual(list(temp_root.iterdir()), [], 'Installer leaked temporary directories')
            finally:
                server.shutdown()
                thread.join()

    def test_bash_matrix(self):
        if not self.bash:
            self.skipTest('Bash unavailable')
        self.check_matrix('bash')

    def test_powershell_matrix(self):
        if not self.powershell:
            self.skipTest('PowerShell unavailable')
        self.check_matrix('powershell')

    def test_bash_download(self):
        if not self.bash:
            self.skipTest('Bash unavailable')
        self.check_remote('bash')

    def test_powershell_download(self):
        if not self.powershell:
            self.skipTest('PowerShell unavailable')
        self.check_remote('powershell')


if __name__ == '__main__':
    unittest.main()
