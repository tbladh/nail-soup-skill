"""Establish a shared starting dashboard without overwriting chosen preferences."""


def ensure_home(api):
    preferences = api('/api/org/preferences')
    current = preferences.get('homeDashboardUID', '')
    if current or preferences.get('homeDashboardId', 0):
        return {'changed': False, 'homeDashboardUID': current, 'preservedOrganizationChoice': True}
    uid = 'nail-soup'
    dashboard = api('/api/dashboards/uid/'+uid)
    if dashboard.get('dashboard', {}).get('uid') != uid:
        raise ValueError('The provisioned overview is unavailable; do not set a broken home dashboard.')
    api('/api/org/preferences', {'homeDashboardUID': uid}, method='PATCH')
    if api('/api/org/preferences').get('homeDashboardUID') != uid:
        raise ValueError('Grafana did not retain the selected organization home dashboard.')
    return {'changed': True, 'homeDashboardUID': uid, 'preservedPersonalChoices': True}
