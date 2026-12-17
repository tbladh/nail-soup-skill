import datetime as dt
import json
import sqlite3
import unittest
import observability as o


class HistoryTests(unittest.TestCase):
    def snapshot(self,stamp):
        return {'generatedAt':stamp,'sources':{k:{'ok':True} for k in ('nodes','pods','deployments','statefulsets','daemonsets','ingresses','endpoints')},
            'serviceErrors':{'policyVersion':2,'attentionState':'up','observedAt':stamp,'observedErrorCount':0,'coverage':dict.fromkeys(('logs','pods','scheduledServices'),True)},
            'nodes':[{'ready':True}],'workloads':[{'kind':'Deployment','healthy':True}],
            'services':[{'probe':{'state':'protected'}}],
            'host':{'observedAt':stamp,'dns':{'udp':True,'tcp':True,'upstream':True}},
            'standaloneHosts':[{'observedAt':stamp,'available':True,'service':'active','dns':{'udp':True,'tcp':True,'publicLookup':True}}]}

    def test_stale_and_failed_sources_never_count_as_passing(self):
        stamp='2026-12-09T18:00:00+00:00';s=self.snapshot(stamp)
        self.assertEqual(set(o.markers(s,o.epoch(stamp)).values()),{'up'})
        s['sources']['pods']['ok']=False
        self.assertEqual(o.markers(s,o.epoch(stamp))['workloads'],'unknown')
        self.assertEqual(set(o.markers(s,o.epoch(stamp)+120).values()),{'unknown'})

    def test_missing_buckets_unknown_and_failure_survives_sparse_sampling(self):
        db=sqlite3.connect(':memory:');db.execute('CREATE TABLE samples(at TEXT,body TEXT)')
        stamp='2026-12-09T18:00:00+00:00';s=self.snapshot(stamp);s['nodes'][0]['ready']=False
        db.execute('INSERT INTO samples VALUES (?,?)',(stamp,json.dumps(s)))
        h=o.timeline(db,'2026-12-09T18:10:00+00:00')
        self.assertEqual(len(h['points']),288)
        failed=next(p for p in h['points'] if p['at']==stamp)
        self.assertEqual(failed['nodes'],'bad')
        self.assertEqual(failed['workloads'],'unknown')
        self.assertTrue(all(p['nodes']=='unknown' for p in h['points'] if not p['samples']))
        db.close()

    def test_legacy_errors_remain_unclassified_with_original_counts(self):
        db=sqlite3.connect(':memory:');db.execute('CREATE TABLE samples(at TEXT,body TEXT)')
        stamp='2026-12-09T18:00:00+00:00';s=self.snapshot(stamp)
        s['serviceErrors']={'observedAt':stamp,'observedErrorCount':7}
        db.execute('INSERT INTO samples VALUES (?,?)',(stamp,json.dumps(s)))
        row=next(p for p in o.timeline(db,'2026-12-09T18:04:00+00:00')['points'] if p['samples'])
        self.assertEqual(row['errors'],'unknown');self.assertEqual(row['errorCount'],7)
        self.assertEqual(row['legacyErrorSamples'],1)
        db.close()

    def test_error_lane_preserves_positive_observations_and_uses_peak_not_sum(self):
        db=sqlite3.connect(':memory:');db.execute('CREATE TABLE samples(at TEXT,body TEXT)')
        for minute,count in ((0,3),(1,3),(2,0)):
            stamp=f'2026-12-09T18:0{minute}:00+00:00';s=self.snapshot(stamp)
            s['serviceErrors']['observedErrorCount']=count
            s['serviceErrors']['attentionState']='warn' if count else 'up'
            db.execute('INSERT INTO samples VALUES (?,?)',(stamp,json.dumps(s)))
        row=next(p for p in o.timeline(db,'2026-12-09T18:04:00+00:00')['points'] if p['samples'])
        self.assertEqual(row['errors'],'warn');self.assertEqual(row['errorCount'],3)
        db.close()
