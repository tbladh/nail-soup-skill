import importlib.util,unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location('grafana_ingress',Path(__file__).resolve().parents[1]/'grafana-ingress.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class GrafanaAccess(unittest.TestCase):
 def test_playbook_json_input_preserves_multiple_networks(self):
  import json,subprocess,sys
  result=subprocess.run([sys.executable,str(Path(m.__file__)), '--origin','https://grafana.apps.birch.test','--operator-networks-json',json.dumps(['192.0.2.4/32','198.51.100.4/32'])],capture_output=True,check=True,text=True)
  docs=json.loads(result.stdout)['items']
  self.assertEqual(docs[0]['spec']['ipAllowList']['sourceRange'],['192.0.2.4/32','198.51.100.4/32'])
  self.assertEqual(docs[1]['spec']['rules'][0]['host'],'grafana.apps.birch.test')
 def test_two_sites_keep_correct_https_csp_and_exact_source_policy(self):
  for suffix,source in [('alpha.test','192.0.2.4/32'),('bravo.test','198.51.100.4/32')]:
   origin='https://grafana.apps.'+suffix;frame='https://home.apps.'+suffix
   docs=m.build(origin,[source])['items'];self.assertEqual(docs[0]['spec']['ipAllowList']['sourceRange'],[source]);self.assertEqual(docs[1]['spec']['rules'][0]['host'],'grafana.apps.'+suffix)
   self.assertIn('grafana-operator-only',docs[1]['metadata']['annotations']['traefik.ingress.kubernetes.io/router.middlewares'])
   grafana=m.module.build('synthetic-control',component='grafana',grafana_origin=origin,frame_origins=[frame])['items']
   rendered=str(grafana);self.assertIn(origin,rendered);self.assertIn(frame,rendered);self.assertNotIn('home.arpa',rendered);self.assertIn('cookie_secure = true',rendered);self.assertIn('enabled = false',rendered)
 def test_rejects_unrestricted_sources_and_injected_origins(self):
  for origin,networks in [('http://grafana.example.test',['192.0.2.1/32']),('https://user:pass@example.test',['192.0.2.1/32']),('https://grafana.example.test\nX: bad',['192.0.2.1/32']),('https://grafana.example.test',['0.0.0.0/0']),('https://grafana.example.test',['0.0.0.0/1']),('https://grafana.example.test',[])]:
   with self.subTest(origin=origin,networks=networks):
    with self.assertRaises(ValueError):m.build(origin,networks)
if __name__=='__main__':unittest.main()
