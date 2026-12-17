"""Synthetic CA creation/renewal checks; never opens an installed CA or OS store."""
import contextlib
import importlib.util
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('site_ca', HERE/'make-site-ca.py')
ca = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ca)


class CertificateTests(unittest.TestCase):
    def invoke(self, directory, *extra, password=b'synthetic-test-passphrase\n'):
        with mock.patch('sys.argv', ['make-site-ca.py', '--directory', str(directory), *extra]), \
             mock.patch.object(ca, 'get_ca_password', return_value=password), \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            ca.main()

    def test_domain_guards_agree_for_dns_and_ingress(self):
        patterns = []
        for path in (HERE/'apps-ingress.yml', HERE.parent/'dns/lan-dns.yml'):
            patterns.append(re.search(r"apps_domain is match\('([^']+)'\)", path.read_text()).group(1))
        for domain in ('apps.home.arpa', 'apps.example.home.arpa', 'apps.lab.test'):
            self.assertTrue(all(re.match(pattern, domain) for pattern in patterns))
        for domain in ('apps..test', '-apps.test', 'apps-.test', 'apps.test-', 'apps.test/evil', 'apps.test\n', '127.0.0.1', 'A.test', 'a'*64+'.test'):
            self.assertFalse(any(re.match(pattern, domain) for pattern in patterns), domain)

    def test_interactive_confirmation_and_no_silent_store_fallback(self):
        with mock.patch('sys.stdin.isatty', return_value=True), mock.patch.object(ca.getpass, 'getpass', side_effect=['long-synthetic-password', 'different-long-password']), mock.patch.object(ca, 'get_password') as store:
            with self.assertRaises(SystemExit):
                ca.get_ca_password(False, True)
            store.assert_not_called()
        with mock.patch('sys.stdin.isatty', return_value=False), mock.patch.object(ca.getpass, 'getpass') as prompt:
            with self.assertRaises(SystemExit):
                ca.get_ca_password(False, True)
            prompt.assert_not_called()
        with mock.patch('sys.stdin.isatty', return_value=True), mock.patch.object(ca.getpass, 'getpass', return_value='existing-short'):
            self.assertEqual(ca.get_ca_password(True, True), b'existing-short\n')
            with self.assertRaises(SystemExit):
                ca.get_ca_password(False, True)

    @unittest.skipUnless(os.name == 'posix' and shutil.which('openssl'), 'Requires Linux private permissions and OpenSSL')
    def test_new_site_renewal_and_wrong_password_preserve_authority(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)/'ca'
            # A new wildcard must not silently replace a missing authority.
            with self.assertRaises(SystemExit):
                self.invoke(directory, '--apps-domain', 'apps.example.test')
            self.assertFalse((directory/'root-ca-key.pem').exists())
            self.invoke(directory, '--apps-domain', 'apps.example.test', '--create-ca')
            key = (directory/'root-ca-key.pem').read_bytes()
            root = (directory/'root-ca.crt').read_bytes()
            self.assertIn(b'BEGIN ENCRYPTED PRIVATE KEY', key)
            self.assertEqual((directory/'root-ca-key.pem').stat().st_mode & 0o777, 0o600)
            initial = (directory/'tls.crt').read_bytes()
            with self.assertRaises(SystemExit):
                self.invoke(directory, '--apps-domain', 'apps.example.test', '--create-ca')
            with self.assertRaises(SystemExit):
                self.invoke(directory, '--apps-domain', 'apps.example.test', password=b'wrong-passphrase\n')
            self.assertEqual((directory/'tls.crt').read_bytes(), initial)
            self.invoke(directory, '--apps-domain', 'apps.second.test')
            self.assertEqual((directory/'root-ca-key.pem').read_bytes(), key)
            self.assertEqual((directory/'root-ca.crt').read_bytes(), root)
            for name in ('auth.apps.example.test', 'auth.apps.second.test'):
                subprocess.run(['openssl', 'verify', '-x509_strict', '-CAfile', str(directory/'root-ca.crt'), '-verify_hostname', name, str(directory/'tls.crt')], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)
            sans = subprocess.check_output(['openssl', 'x509', '-in', str(directory/'tls.crt'), '-noout', '-ext', 'subjectAltName']).decode()
            self.assertNotIn('ca.local', sans)


if __name__ == '__main__':
    unittest.main()
