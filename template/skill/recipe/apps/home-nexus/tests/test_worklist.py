import datetime as dt
from pathlib import Path
import tempfile
import unittest

import worklist as w


def fixture(packages=None):
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    snapshot = {'generatedAt':now, 'sources':{k:{'ok':True,'observedAt':now} for k in ('nodes','pods','deployments','statefulsets','daemonsets')}, 'nodes':[{'name':'host','ready':True}]}
    security = {'generatedAt':now, 'items':[{'component':'Ubuntu packages', 'target':'host',
        'installed':'Ubuntu', 'available':'1 security update', 'state':'urgent' if packages else 'current',
        'evidenceComplete':True, 'packages':[dict(p) for p in (packages or [])], 'checkedAt':now, 'notes':[]}]}
    return snapshot, security


PKG = {'package':'test-lib', 'installed':'1.0', 'fixed':'1.1'}


class Workflow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'workflow.sqlite3'

    def reconcile(self, snapshot, security):
        result = w.reconcile(snapshot, security, self.path)
        return {**security, 'workItems':result}

    def test_backend_creates_one_stable_task_per_package(self):
        s, sec = fixture([PKG, {**PKG,'package':'another'}])
        first = self.reconcile(s, sec)['workItems']
        sec['items'][0]['packages'][0]['installed'] = '1.0.1'
        second = self.reconcile(s, sec)['workItems']
        self.assertEqual({i['id'] for i in first}, {i['id'] for i in second})
        self.assertEqual(len(first), 2)
        self.assertTrue(all(i['evidenceOrigin']=='algorithmic' for i in first))

    def test_claim_survives_refresh_and_cannot_override_evidence(self):
        s, sec = fixture([PKG])
        live = self.reconcile(s, sec)
        task = live['workItems'][0]['id']
        w.transition(task, 'claim', 'agent-1', 'Inspect source', live, self.path)
        live = self.reconcile(s, sec)
        self.assertEqual(live['workItems'][0]['status'], 'in-progress')
        self.assertEqual(live['workItems'][0]['assignee'], 'agent-1')
        self.assertFalse(live['workItems'][0]['resolutionVerified'])
        with self.assertRaises(ValueError):
            w.transition(task, 'close', 'agent-1', 'I think it is fixed', live, self.path)
        with self.assertRaises(ValueError):
            w.transition(task, 'claim', 'agent-2', 'Concurrent claim', live, self.path)

    def test_fresh_resolution_allows_explicit_close_and_recurrence_reopens(self):
        s, sec = fixture([PKG])
        task = self.reconcile(s, sec)['workItems'][0]['id']
        s, sec = fixture()
        live = self.reconcile(s, sec)
        self.assertTrue(live['workItems'][0]['resolutionVerified'])
        self.assertEqual(live['workItems'][0]['status'], 'closed')
        self.assertEqual(live['workItems'][0]['activity'][-1]['action'],'auto-closed')
        w.transition(task, 'close', 'agent', 'Verified package check', live, self.path)
        closed = self.reconcile(s, sec)['workItems'][0]
        self.assertEqual(closed['status'], 'closed')
        self.assertEqual(closed['installed'], '1.0')
        self.assertIn('Last observed', closed['versionMeaning'])
        s, sec = fixture([PKG])
        reopened = self.reconcile(s, sec)['workItems'][0]
        self.assertEqual(reopened['status'], 'open')
        self.assertEqual(reopened['activity'][-1]['actor'], 'backend')

    def test_missing_node_and_stale_or_failed_evidence_never_resolve(self):
        s, sec = fixture([PKG])
        task = self.reconcile(s, sec)['workItems'][0]['id']
        live = self.reconcile(s, {**sec,'items':[]})
        self.assertFalse(live['workItems'][0]['resolutionVerified'])
        for invalid in ('incomplete','failed','stale'):
            s, sec = fixture()
            if invalid == 'incomplete': sec['items'][0]['evidenceComplete'] = False
            if invalid == 'failed': s['sources']['nodes']['ok'] = False
            if invalid == 'stale': s['generatedAt'] = '2000-01-01T00:00:00+00:00'
            live = self.reconcile(s, sec)
            self.assertFalse(live['workItems'][0]['resolutionVerified'], invalid)
            with self.assertRaises(ValueError):
                w.transition(task, 'close', 'agent', 'Attempt', live, self.path)

    def test_unknown_task_cannot_be_entered_by_hand(self):
        s, sec = fixture()
        live = self.reconcile(s, sec)
        with self.assertRaises(ValueError):
            w.transition('SEC-manual', 'claim', 'agent', 'Manual item', live, self.path)

    def test_task_fans_out_to_real_workload_node_placements(self):
        s, sec = fixture()
        s['workloads'] = [{'namespace':'kube-system','name':'dns','pods':[{'node':'one'},{'node':'two'}]}]
        sec['items'] = [{'component':'CoreDNS','target':'kube-system/dns','installed':'1.0',
                         'available':'1.1','state':'update','checkedAt':s['generatedAt']}]
        rows = self.reconcile(s, sec)['workItems']
        self.assertEqual({r['node'] for r in rows}, {'one','two'})
        self.assertEqual(len({r['id'] for r in rows}), 2)

    def test_inventory_coverage_task_resolves_from_the_specific_source(self):
        s, sec = fixture()
        s['sources']['pods'] = {'ok':False}
        sec['items'] = [{'component':'Inventory evidence','target':'pods','installed':'Unavailable','state':'unknown'}]
        self.assertFalse(self.reconcile(s, sec)['workItems'][0]['resolutionVerified'])
        s['sources']['pods'] = {'ok':True,'observedAt':s['generatedAt']}
        self.assertTrue(self.reconcile(s, {'generatedAt':s['generatedAt'],'items':[]})['workItems'][0]['resolutionVerified'])

    def test_distinct_unmapped_images_are_retained_and_mapping_can_resolve_them(self):
        s, sec = fixture()
        s['workloads'] = [{'namespace':'kube-system','name':'dns','pods':[{'node':'host'}]}]
        sec['items'] = [{'component':'Release mapping missing','target':'kube-system/dns','installed':'Unverified',
                         'state':'unknown','image':image} for image in ('one@sha256:a','two@sha256:b')]
        self.assertEqual(len(self.reconcile(s, sec)['workItems']), 2)
        sec['items'] = [{'component':'CoreDNS','target':'kube-system/dns','installed':'1.0',
                         'available':'1.0','state':'current','identityVerified':True,'checkedAt':s['generatedAt']}]
        rows = self.reconcile(s, sec)['workItems']
        self.assertTrue(all(r['resolutionVerified'] for r in rows))

    def test_rollout_current_revision_cannot_hide_a_vulnerable_old_revision(self):
        s,sec=fixture()
        s['workloads']=[{'namespace':'kube-system','name':'proxy','pods':[{'node':'host','phase':'Running'}]}]
        base={'identityVerified':True,'component':'Traefik','target':'kube-system/proxy','checkedAt':s['generatedAt']}
        sec['items']=[{**base,'installed':'3.7.19','available':'3.8.1','state':'urgent'},
                      {**base,'installed':'3.8.1','available':'3.8.1','state':'current'}]
        row=self.reconcile(s,sec)['workItems'][0]
        self.assertEqual(row['assessment'],'urgent')
        self.assertFalse(row['resolutionVerified'])
        self.assertIn('3.7.19',row['installed'])

    def test_relocation_requires_a_healthy_old_node_and_complete_current_replacement(self):
        s,sec=fixture()
        s['workloads']=[{'namespace':'kube-system','name':'proxy','pods':[{'node':'host','phase':'Running'}]}]
        base={'identityVerified':True,'component':'Traefik','target':'kube-system/proxy','checkedAt':s['generatedAt']}
        sec['items']=[{**base,'installed':'3.7.19','available':'3.8.1','state':'urgent'}]
        old_id=self.reconcile(s,sec)['workItems'][0]['id']
        s['nodes'].append({'name':'other','ready':True})
        s['workloads'][0]['pods']=[{'node':'other','phase':'Running'}]
        sec['items']=[{**base,'installed':'3.8.1','available':'3.8.1','state':'current'}]
        rows=self.reconcile(s,sec)['workItems']
        self.assertTrue(next(r for r in rows if r['id']==old_id)['resolutionVerified'])
        s['nodes'][0]['ready']=False
        rows=self.reconcile(s,sec)['workItems']
        self.assertFalse(next(r for r in rows if r['id']==old_id)['resolutionVerified'])

    def test_summary_is_superseded_even_with_new_package_findings(self):
        s,sec=fixture();sec['items'][0]['state']='unknown'
        old=self.reconcile(s,sec)['workItems'][0]['id']
        s,sec=fixture([PKG]);rows=self.reconcile(s,sec)['workItems']
        prior=next(r for r in rows if r['id']==old)
        self.assertEqual(prior['status'],'closed')
        self.assertTrue(any(r['status']=='open' and r['package']=='test-lib' for r in rows))
        self.assertEqual(len([h for h in prior['activity'] if h['action']=='auto-closed']),1)
        prior=next(r for r in self.reconcile(s,sec)['workItems'] if r['id']==old)
        self.assertEqual(len([h for h in prior['activity'] if h['action']=='auto-closed']),1)

    def test_mapping_resolves_while_release_update_remains_open(self):
        s,sec=fixture();s['workloads']=[{'namespace':'kube-system','name':'proxy','pods':[{'node':'host','phase':'Running'}]}]
        sec['items']=[{'component':'Release mapping missing','target':'kube-system/proxy','state':'unknown','image':'old'}]
        old=self.reconcile(s,sec)['workItems'][0]['id']
        sec['items']=[{'component':'Traefik','target':'kube-system/proxy','installed':'3.8.1','available':'3.8.2','state':'update','identityVerified':True}]
        rows=self.reconcile(s,sec)['workItems']
        self.assertEqual(next(r for r in rows if r['id']==old)['status'],'closed')
        self.assertTrue(any(r['component']=='Traefik' and r['status']=='open' for r in rows))

    def test_missing_placement_source_cannot_resolve_mapping(self):
        s,sec=fixture();s['workloads']=[{'namespace':'kube-system','name':'proxy','pods':[{'node':'host','phase':'Running'}]}]
        sec['items']=[{'component':'Release mapping missing','target':'kube-system/proxy','state':'unknown','image':'old'}]
        old=self.reconcile(s,sec)['workItems'][0]['id']
        s['sources'].pop('pods')
        sec['items']=[{'component':'Traefik','target':'kube-system/proxy','state':'update','identityVerified':True}]
        prior=next(r for r in self.reconcile(s,sec)['workItems'] if r['id']==old)
        self.assertFalse(prior['resolutionVerified']);self.assertNotEqual(prior['status'],'closed')


if __name__ == '__main__':
    unittest.main()
