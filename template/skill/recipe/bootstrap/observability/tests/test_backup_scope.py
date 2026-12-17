import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('observability_backup',Path(__file__).resolve().parents[1]/'observability-backup.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


class ScopedRecovery(unittest.TestCase):
    def exercise(self, replicas, fails=False):
        calls=[]
        def kube(*args):
            calls.append(args)
            if args[:2]==('get','deployment'):return json.dumps({'spec':{'replicas':replicas}}).encode()
            return b''
        def command(*args,**kwargs):
            if fails:raise RuntimeError('Synthetic storage failure')
            return b'{"message_type":"summary","snapshot_id":"synthetic-snapshot"}\n'
        with tempfile.TemporaryDirectory() as name:
            marker=Path(name)/'paused.json'
            with patch.object(module,'RESUME',marker),patch.object(module,'kube',side_effect=kube),patch.object(module,'command',side_effect=command):
                if fails:
                    with self.assertRaises(RuntimeError):module.quiesced_snapshot('grafana',[Path('/synthetic/data')],['grafana'])
                else:self.assertEqual(module.quiesced_snapshot('grafana',[Path('/synthetic/data')],['grafana']),'synthetic-snapshot')
            self.assertFalse(marker.exists())
        return calls

    def test_storage_failure_resumes_only_the_affected_service(self):
        calls=self.exercise(1,True)
        self.assertIn(('scale','deployment/grafana','--replicas=1'),calls)
        self.assertFalse(any('loki' in str(call) or 'mimir' in str(call) or 'tempo' in str(call) for call in calls))

    def test_disabled_service_is_not_started_by_a_snapshot(self):
        calls=self.exercise(0)
        self.assertFalse(any(call[0] in ('scale','wait','rollout') for call in calls))

    def test_successful_snapshot_resumes_the_original_replica_count(self):
        calls=self.exercise(1)
        self.assertEqual([call for call in calls if call[0]=='scale'],[
            ('scale','deployment/grafana','--replicas=0'),('scale','deployment/grafana','--replicas=1')])
