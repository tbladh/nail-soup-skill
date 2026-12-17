import unittest
import sys
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from grafana_defaults import ensure_home


class DefaultDashboard(unittest.TestCase):
    def test_inheritance_uses_existing_dashboard_without_changing_other_preferences(self):
        api = Mock(side_effect=[{'homeDashboardUID': '', 'theme': 'light', 'timezone': 'browser'},
                                {'dashboard': {'uid': 'nail-soup'}}, {'message': 'Preferences updated'},
                                {'homeDashboardUID': 'nail-soup', 'theme': 'light'}])
        self.assertTrue(ensure_home(api)['changed'])
        self.assertEqual(api.call_args_list[2].args, ('/api/org/preferences', {'homeDashboardUID': 'nail-soup'}))
        self.assertEqual(api.call_args_list[2].kwargs, {'method': 'PATCH'})

    def test_selected_or_explicit_global_default_is_preserved(self):
        for selected in ('team-overview', 'global-home', 'nail-soup'):
            api = Mock(return_value={'homeDashboardUID': selected})
            self.assertFalse(ensure_home(api)['changed'])
            self.assertEqual(api.call_count, 1)

    def test_missing_dashboard_does_not_change_home(self):
        api = Mock(side_effect=[{}, {'dashboard': {'uid': 'unexpected'}}])
        with self.assertRaises(ValueError):
            ensure_home(api)
        self.assertEqual(api.call_count, 2)
