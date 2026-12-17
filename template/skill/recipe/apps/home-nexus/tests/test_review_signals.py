import datetime as dt
import json
import re
import unittest
from unittest.mock import patch

import observability
import review
import review_health
import service_errors


class ReviewSignalsTests(unittest.TestCase):
    def test_log_classification_and_stable_workload_aggregation(self):
        for line in ('{"level":"ERROR","message":"private"}', 'level=fatal msg=private', 'ERROR: private'):
            self.assertRegex(line,service_errors.ERROR_PATTERN)
        self.assertIsNone(re.search(service_errors.ERROR_PATTERN,'{"level":"info","message":"no error"}'))
        self.assertIsNone(re.search(service_errors.ERROR_PATTERN,'level=warn msg=gRPC err="rpc error: code = NotFound"'))
        snapshot={'workloads':[{'namespace':'app','name':'api','pods':[{'namespace':'app','name':'api-one'},{'namespace':'app','name':'api-two'}]}],
                  'pods':[{'namespace':'app','name':'api-one','phase':'Running','containerStates':[{'waitingReason':'CrashLoopBackOff'}]}]}
        series=[{'metric':{'filename':'/var/log/pods/app_'+p+'_uid/web/0.log'},'value':[0,'2']} for p in ('api-one','api-two')]
        series.append({'metric':{'node':'control','unit':'home-access.service'},'value':[0,'3']})
        result=service_errors.aggregate(snapshot,'now',series,[{'unit':'nail-soup-review.service','active':'failed'}],{'logs':True})
        self.assertEqual(result['logErrorsByService'],{'app/api':4,'control/home-access.service':3})
        self.assertEqual(result['observedErrorCount'],9)
        self.assertNotIn('private',json.dumps(result))
        queries=service_errors.log_queries()
        self.assertEqual(len(queries),3)
        self.assertIn('level=~',queries[1]);self.assertIn('level!~',queries[2])

    def test_routine_tempo_does_not_hide_unexpected_or_critical_errors(self):
        snap={'workloads':[{'namespace':'home-observability','name':'tempo','pods':[{'namespace':'home-observability','name':'tempo-one'}]}]}
        metric={'filename':'/var/log/pods/home-observability_tempo-one_uid/tempo/0.log'}
        row=lambda n,kind:{'metric':metric,'value':[0,str(n)],'_classification':kind}
        coverage=dict.fromkeys(('logs','pods','scheduledServices'),True)
        result=service_errors.aggregate(snap,'now',[row(2,'raw'),row(2,'routine')],[],coverage)
        self.assertEqual(result['attentionState'],'up')
        self.assertEqual(result['logErrorCount'],2)
        self.assertEqual(result['routineLogCount'],2)
        result=service_errors.aggregate(snap,'now',[row(3,'raw'),row(2,'routine')],[],coverage)
        self.assertEqual(result['attentionState'],'warn')
        self.assertEqual(result['unexpectedLogCount'],1)
        result=service_errors.aggregate(snap,'now',[row(3,'raw'),row(2,'routine'),row(1,'critical')],[],coverage)
        self.assertEqual(result['attentionState'],'bad')
        self.assertEqual(service_errors.aggregate(snap,'now',[],[],{})['attentionState'],'unknown')
        idle='caller=backendworker.go:543 msg="error calling scheduler" err="rpc error: code = NotFound desc = no jobs found"'
        self.assertRegex(idle,service_errors.TEMPO_IDLE_PATTERN)
        self.assertIsNone(re.search(service_errors.TEMPO_IDLE_PATTERN,idle.replace('NotFound','Unavailable')))
        self.assertIsNone(re.search(service_errors.TEMPO_IDLE_PATTERN,idle.replace('no jobs found','permission denied')))

    def test_partial_coverage_never_claims_no_errors(self):
        stamp='2026-12-10T12:00:00+00:00'
        s={'generatedAt':stamp,'serviceErrors':{'observedAt':stamp,'observedErrorCount':0,'coverage':{'logs':False}}}
        self.assertEqual(observability.markers(s,observability.epoch(stamp))['errors'],'unknown')
        s['serviceErrors']['observedErrorCount']=2
        self.assertEqual(observability.markers(s,observability.epoch(stamp))['errors'],'unknown')
        s['serviceErrors'].update(policyVersion=2,attentionState='warn')
        self.assertEqual(observability.markers(s,observability.epoch(stamp))['errors'],'warn')
        self.assertEqual(observability.markers(s,observability.epoch(stamp)+120)['errors'],'unknown')

    def test_repeated_error_states_are_aggregated_without_inflating_failed_units(self):
        rows=[(f'2026-12-10T12:0{i}:00+00:00',json.dumps({'serviceErrors':{'logErrorsByService':{'app/api':2},
            'failedServices':[{'unit':'nail-soup-review.service'}],'coverage':dict.fromkeys(('logs','pods','scheduledServices'),True)}})) for i in range(5)]
        history=review.health_history(rows)['serviceErrors']
        self.assertEqual(len(history['byService']),2)
        unit=next(g for g in history['byService'] if g['service'].startswith('control/'))
        self.assertEqual(unit['samplesWithErrors'],5);self.assertEqual(unit['maxFailedUnits'],1)
        self.assertEqual(history['completeSamples'],5)

    def test_review_failure_overdue_and_recovery(self):
        at=dt.datetime(2026,12,10,12,tzinfo=dt.timezone.utc)
        success={'generatedAt':'2026-12-10T11:50:00Z'}
        failed={'lastAttemptAt':'2026-12-10T11:55:00Z','ok':False,'error':'HTTP 400'}
        self.assertEqual(review_health.project(success,failed,at)['refreshStatus'],'failed')
        failed['lastAttemptAt']='2026-12-10T11:40:00Z'
        self.assertEqual(review_health.project(success,failed,at)['refreshStatus'],'available')
        self.assertEqual(review_health.project(success,{},at)['refreshStatus'],'overdue')
        self.assertEqual(review_health.project({},failed,at)['refreshStatus'],'failed')
        self.assertTrue(review_health.project({'generatedAt':'invalid'}, {},at)['stale'])

    def test_renderer_preserves_ids_and_escapes_cells(self):
        packet={'id':'R-test','generatedAt':'2026-12-10T12:00:00+00:00','evidence':[
            {'id':'H-status','kind':'markers','observation':[{'component':'api|one','count':3},{'component':'two','count':None}]}]}
        rendered=review.render_report(packet)
        data=json.loads(rendered.split('BEGIN OBSERVATIONS\n')[1].split('\nEND OBSERVATIONS')[0])
        self.assertEqual(data['evidence'],packet['evidence'])

    def test_token_budget_preserves_full_input_and_explicitly_marks_fallback(self):
        packet={'id':'R-test','generatedAt':'2026-12-10T12:00:00+00:00','evidence':[
            {'id':name,'kind':'markers','observation':{}} for name in ('H-status','H-history','H-week','H-current')]}
        packet['text']=review.render_report(packet)
        full,_,budget=review.fit_review_input(packet,{},'unused',counter=lambda *args:3000)
        self.assertEqual(full['text'],packet['text']);self.assertFalse(budget['aggregationFallback'])
        counts=iter((64000,4000))
        selected,_,budget=review.fit_review_input(packet,{},'unused',counter=lambda *args:next(counts))
        self.assertTrue(budget['aggregationFallback']);self.assertIn('modelSelection',selected)
        self.assertEqual({e['id'] for e in selected['evidence']},{'H-status','H-current','H-history','H-week'})
        with self.assertRaisesRegex(ValueError,'Required evidence'):
            review.fit_review_input(packet,{},'unused',counter=lambda *args:65000)

    def test_counter_rejects_wrong_tokenizer(self):
        with patch.object(review,'fetch',return_value={'tokenizer_type':'openai_tokenizer','total_tokens':1}):
            with self.assertRaisesRegex(ValueError,'Model-specific tokenizer'):
                review.count_tokens({'gateway':'unused'},[],'unused')
