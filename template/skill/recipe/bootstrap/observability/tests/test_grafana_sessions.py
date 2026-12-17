import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError

spec = importlib.util.spec_from_file_location('grafana_check', Path(__file__).resolve().parents[1]/'grafana-sso-check.py')
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class SessionReconciliation(unittest.TestCase):
    def test_exact_identity_revoked(self):
        api = Mock(side_effect=[{'login': 'external-subject', 'id': 42, 'isGrafanaAdmin': False}, {'message': 'logged out'}])
        self.assertEqual(check.reconcile(api, ['external-subject']), 1)
        api.assert_called_with('/api/admin/users/42/logout', {}, 'POST')

    def test_unrelated_native_or_global_admin_is_never_logged_out(self):
        for user in [{'login': 'admin', 'id': 1}, {'login': 'external-subject', 'id': 2, 'isGrafanaAdmin': True}]:
            api = Mock(return_value=user)
            with self.assertRaises(ValueError):
                check.reconcile(api, ['external-subject'])
            self.assertEqual(api.call_count, 1)

    def test_only_absent_user_is_ignorable(self):
        api = Mock(side_effect=HTTPError('http://synthetic', 404, '', {}, None))
        self.assertEqual(check.reconcile(api, ['absent']), 0)
        api = Mock(side_effect=HTTPError('http://synthetic', 503, '', {}, None))
        with self.assertRaises(HTTPError):
            check.reconcile(api, ['unknown'])
