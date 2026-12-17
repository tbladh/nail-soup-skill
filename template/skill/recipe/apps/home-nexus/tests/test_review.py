import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import review


class ReviewTests(unittest.TestCase):
    def test_tokenizer_uses_the_selected_sites_model(self):
        for model in ('site-a-review', 'site-b-review'):
            with patch.object(review, 'fetch', return_value={'tokenizer_type':'huggingface_tokenizer','total_tokens':123}) as fetch:
                self.assertEqual(review.count_tokens({'gateway':'https://example.test','model':model}, [], 'synthetic-key'), 123)
                self.assertEqual(fetch.call_args.args[2]['model'], model)

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.patch=patch.object(review,'ROOT',Path(self.temp.name));self.patch.start()
        self.db=review.connect()

    def tearDown(self):
        self.db.close();self.patch.stop();self.temp.cleanup()

    def test_history_then_review_without_backup(self):
        public=review.ROOT/'public'
        public.mkdir()
        snapshot={'security':{'counts':{'update':4,'urgent':0}},
                  'observability':{'points':[{'samples':999}]}}
        with patch.object(review,'PUBLIC',public), patch.object(review,'kube',return_value=[]), \
             patch.object(review,'ingest_audit'), patch.object(review.service_errors,'observe',return_value={}), \
             patch.object(review.subprocess,'check_output',return_value=json.dumps(snapshot)), \
             patch.object(review,'fetch',side_effect=AssertionError('collection requested inference')):
            for count in (1,2):
                review.collect({'expectedNodes':[]})
                timeline=json.loads((public/'observability.json').read_text())
                self.assertEqual(sum(p['samples'] for p in timeline['points']),count)
            self.assertNotIn('observability',json.loads(self.db.execute('SELECT body FROM samples').fetchone()[0]))
            packet=review.packet({})
        evidence={e['id']:e['observation'] for e in packet['evidence']}
        self.assertEqual(evidence['H-history']['sampleCount'],2)
        self.assertEqual(evidence['H-status']['versionAndSecurityAssessmentCounts'],snapshot['security']['counts'])
        self.assertEqual(evidence['H-status']['operationsBackup']['status'],'No verified operations backup receipt')
        self.assertIn('security impact from version counts',review.review_messages(packet)[-1]['content'])

    def test_baseline_is_not_credential_addition_and_removal_has_no_invented_actor(self):
        self.assertEqual(review.inventory(self.db,'keys',{'alice/key':'fingerprint'},'2026-12-09T10:00:00+00:00'),[])
        changes=review.inventory(self.db,'keys',{},'2026-12-09T10:01:00+00:00')
        self.assertEqual(len(changes),1)
        change=json.loads(self.db.execute('SELECT body FROM changes').fetchone()[0])
        self.assertIsNone(change['after'])
        self.assertIn('unknown',change['actor'])

    def test_repeated_event_samples_do_not_inflate_occurrences(self):
        row={'metadata':{'uid':'one'},'reason':'BackOff','count':3,'message':'token=abc Bearer xyz', 'lastTimestamp':'2026-12-09T10:00:00Z'}
        review.ingest_events(self.db,[row],'now');review.ingest_events(self.db,[row],'now')
        stored=self.db.execute('SELECT count,body FROM events').fetchone()
        self.assertEqual(stored[0],3)
        self.assertNotIn('abc',stored[1]);self.assertNotIn('xyz',stored[1])

    def test_history_distinguishes_recovery_and_restart_delta(self):
        rows=[]
        for i,ready in enumerate((True,False,True)):
            rows.append((f'2026-12-09T10:0{i}:00+00:00',json.dumps({'nodes':[{'name':'one','ready':ready}], 'pods':[{'name':'p','namespace':'n','restarts':5+i}]})))
        result=review.health_history(rows)
        self.assertEqual(len(result['transitions']),1)
        self.assertEqual(result['transitions'][0]['count'],2)
        self.assertTrue(result['transitions'][0]['after'])
        self.assertEqual(result['restartDeltas'],{'n/unmapped-pods':2})
        self.assertEqual(result['maxCollectionGapSeconds'],60)

    def test_mechanical_checks_never_reject_or_evaluate_prose(self):
        packet={'evidence':[{'id':'H-current'}]}
        text='No unauthorized writes. Fully operational; SQLite integrity for Loki. system:invented at 12:34. [H-current]'
        self.assertEqual(review.format_summary(text,packet),(text,['H-current'],[]))
        text='<script>\n\nSecond\n\nThird [H-missing] [seconds:-1] [broken'
        rendered,ids,issues=review.format_summary(text,packet)
        self.assertEqual(rendered,text)
        self.assertEqual(ids,[])
        self.assertIn('Expected one or two paragraphs.',issues)
        self.assertIn('Unresolved bracket tag: [H-missing]',issues)
        self.assertIn('Unresolved bracket tag: [seconds:-1]',issues)
        self.assertIn('Malformed bracket tag.',issues)
        self.assertEqual(review.format_summary('Age [seconds:2684] ago. [H-current]',packet)[2],[])
        self.assertTrue(review.format_summary('',packet)[2])

    def test_new_assessment_replaces_previous_even_when_incomplete_and_malformed(self):
        packet={'id':'R-new','generatedAt':review.now(),'windowStart':review.now(),
                'windowEnd':review.now(),'evidence':[{'id':'H-current'}]}
        review.atomic(review.ROOT/'packet.json',packet)
        public=review.ROOT/'public';public.mkdir()
        review.atomic(public/'review.json',{'text':'Old assessment'})
        text='Latest assessment [H-missing] [seconds:abc]. Fully operational.'
        response={'choices':[{'finish_reason':'length','message':{'content':text}}]}
        original=Path.read_text
        def read(path,*args,**kwargs):
            return 'test-key' if str(path)=='/etc/nail-soup-review/gateway-key' else original(path,*args,**kwargs)
        with patch.object(review,'PUBLIC',public), patch.object(Path,'read_text',read), \
             patch.object(review,'fit_review_input',return_value=(packet,[],{})), \
             patch.object(review,'fetch',return_value=response), patch.object(review,'trace_review',return_value=None):
            review.review({'gateway':'https://example.test'})
        result=json.loads((public/'review.json').read_text())
        self.assertEqual(result['text'],text)
        self.assertEqual(result['reportId'],'R-new')
        self.assertIn('Model output may be incomplete.',result['formatIssues'])
        self.assertIn('Unresolved bracket tag: [H-missing]',result['formatIssues'])
        self.assertTrue(json.loads((public/'review-status.json').read_text())['ok'])
        self.assertEqual(json.loads((public/'review-input.json').read_text())['id'],'R-new')

    def test_audit_projection_never_retains_bodies_or_tokens(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory,'audit.log').write_text(json.dumps({'auditID':'x','stage':'ResponseComplete','verb':'create',
                'objectRef':{'resource':'secrets','name':'test'},'user':{'username':'operator'},
                'requestObject':{'data':{'secret':'never-retain'}},'responseObject':{'token':'never-retain'}})+'\n')
            review.ingest_audit(self.db,Path(directory))
        raw=self.db.execute('SELECT body FROM audits').fetchone()[0]
        self.assertNotIn('never-retain',raw);self.assertIn('operator',raw)

    def test_many_disposable_pod_events_are_aggregated_without_losing_counts(self):
        stamp=review.now()
        self.db.execute('INSERT INTO samples VALUES (?,?)',(stamp,json.dumps({'reviewCoverage':{},'pods':[],'workloads':[]})))
        rows=[{'metadata':{'uid':str(i)},'type':'Normal','reason':'Started','count':2,
               'involvedObject':{'kind':'Pod','namespace':'example','name':'disposable-'+str(i)},
               'message':'Started a test container','lastTimestamp':stamp} for i in range(1000)]
        review.ingest_events(self.db,rows,stamp);self.db.commit()
        with patch.object(review,'PUBLIC',Path(self.temp.name)):
            packet=review.packet({})
        groups=[e['observation'] for e in packet['evidence'] if e['kind']=='event group']
        self.assertEqual(len(groups),1)
        self.assertEqual(groups[0]['occurrences'],2000)
        self.assertEqual(groups[0]['distinctTargets'],1000)
        self.assertEqual(len(groups[0]['sampleTargets']),2)
        self.assertLess(packet['characters'],85000)

    def test_repeated_changes_and_disposable_jobs_do_not_add_report_rows(self):
        stamp=review.now()
        snapshot={'reviewCoverage':{},'observability':{'points':['do-not-duplicate']},'pods':[],
            'workloads':[{'kind':'Job','namespace':'app','name':'job-'+str(i)} for i in range(500)]}
        self.db.execute('INSERT INTO samples VALUES (?,?)',(stamp,json.dumps(snapshot)))
        for i in range(200):
            body={'source':'versions','resource':'app/api','before':i,'after':i+1,'actor':'unknown'}
            self.db.execute('INSERT INTO changes(id,at,kind,body) VALUES (?,?,?,?)',('C-'+str(i),stamp,'versions',json.dumps(body)))
        self.db.commit()
        with patch.object(review,'PUBLIC',Path(self.temp.name)):
            packet=review.packet({})
        groups=[e['observation'] for e in packet['evidence'] if e['kind']=='change aggregate']
        self.assertEqual(len(groups),1);self.assertEqual(groups[0]['count'],200)
        self.assertEqual(groups[0]['before'],0);self.assertEqual(groups[0]['after'],200)
        self.assertEqual(len(groups[0]['sampleChangeIds']),3)
        current=next(e['observation'] for e in packet['evidence'] if e['id']=='H-current')
        self.assertEqual(current['workloads'],[])
        self.assertEqual(current['jobTotalsByNamespace']['app']['total'],500)
        self.assertNotIn('observability',current)

    def test_metadata_collection_fails_closed_on_a_full_secret_response(self):
        with patch.object(review.subprocess,'check_output',return_value=b'{"kind":"SecretList","items":[{"data":{"secret":"unusable-test"}}]}'):
            with self.assertRaises(ValueError):review.kube('/api/v1/secrets',metadata=True)


if __name__=='__main__':unittest.main()
