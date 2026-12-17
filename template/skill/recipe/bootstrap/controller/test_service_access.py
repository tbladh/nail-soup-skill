import importlib.util
import io
import json
import sys
from pathlib import Path
import unittest
import types
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
spec = importlib.util.spec_from_file_location('service_access', Path(__file__).with_name('service_access.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class ServiceAccess(unittest.TestCase):
    def setUp(self):
        prefix = patch.object(m, 'credential_prefix', return_value='nail-soup/synthetic/')
        prefix.start()
        self.addCleanup(prefix.stop)

    def test_import_and_failure_never_emit_secret(self):
        from unittest.mock import Mock
        vault = Mock()
        vault.get_password.return_value = None
        modules = {'keyring': types.ModuleType('keyring'),
                   'keyring.backends': types.ModuleType('keyring.backends'),
                   'keyring.backends.Windows': types.ModuleType('keyring.backends.Windows')}
        modules['keyring.backends.Windows'].WinVaultKeyring = lambda: vault
        args = ['access', '--site', 'alpha', '--origin', 'https://example.test',
                '--account', 'operator', '--credential', 'grafana']
        fields = {'grafana': ('operator_password', 'grafana')}
        with patch.dict('sys.modules', modules), patch.object(m.sys, 'platform', 'win32'):
            with patch.object(m.sys, 'argv', args + ['--install-from-controller', '--controller-credentials', '/protected/file']), patch.object(m.subprocess, 'run') as run, patch('sys.stdout', new_callable=io.StringIO) as output:
                run.return_value.stdout = b'{"operator_password":"secret-value"}'
                m.main('observability', fields)
                self.assertNotIn('secret-value', output.getvalue())
                self.assertEqual(vault.set_password.call_args.args[-1], 'secret-value')
            vault.get_password.return_value = 'existing-secret'
            with patch.object(m.sys, 'argv', args + ['--install-from-controller']), self.assertRaises(SystemExit) as failure:
                m.main('observability', fields)
            self.assertNotIn('existing-secret', str(failure.exception))

    def test_sites_and_origins_have_separate_custody(self):
        first = m.service_key('alpha', 'https://auth.example.test', 'ai')
        self.assertNotEqual(first, m.service_key('beta', 'https://auth.example.test', 'ai'))
        self.assertNotEqual(first, m.service_key('alpha', 'https://other.example.test', 'ai'))
        self.assertEqual(first, m.service_key('alpha', 'https://AUTH.example.test:443/', 'ai'))

    def test_rejects_unsafe_origins(self):
        for value in ['http://example.test', 'https://u:p@example.test', 'https://example.test/path',
                      'https://example.test?q=1', 'https://example.test\n']:
            with self.subTest(value=value), self.assertRaises(ValueError):
                m.origin(value)

    def test_verification_checks_identity_and_hides_response(self):
        for protocol, body in [('grafana', {'login':'operator'}),
                               ('chat', {'email':'operator','token':'private-token'}),
                               ('coding', {'data':[]})]:
            with patch.object(m.urllib.request, 'build_opener') as build, patch('sys.stdout', new_callable=io.StringIO) as output:
                response = build.return_value.open.return_value.__enter__.return_value
                response.read.return_value = json.dumps(body).encode()
                m.verify('https://example.test', 'operator', 'private-password', protocol)
                self.assertEqual(output.getvalue(), '')
                request = build.return_value.open.call_args.args[0]
                self.assertTrue(request.full_url.startswith('https://example.test/'))
        with patch.object(m.urllib.request, 'build_opener') as build:
            build.return_value.open.return_value.__enter__.return_value.read.return_value = b'{"login":"other"}'
            with self.assertRaises(ValueError):
                m.verify('https://example.test', 'operator', 'private-password', 'grafana')

    def test_redirect_is_rejected(self):
        with self.assertRaises(ValueError):
            m.NoRedirect().redirect_request(None, None, 302, '', {}, 'https://other.test')


if __name__ == '__main__':
    unittest.main()
