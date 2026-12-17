import importlib.util,json,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer

spec=importlib.util.spec_from_file_location('cpu_inference',Path(__file__).resolve().parents[1]/'cpu-inference.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def config():return dict(schema=1,node='synthetic-control',image='docker.io/ollama/ollama@sha256:'+'1'*64,model='qwen3:0.6b',modelDigest='2'*64,memoryMiB=2048,cpuMillis=1000,context=1024,storageGiB=4,clients=[dict(namespace='platform-system',app='home-nexus')])

class CPUProfile(unittest.TestCase):
 def test_no_gpu_or_public_management_and_only_scoped_peers(self):
  docs=m.build(config())['items'];deploy=next(x for x in docs if x['kind']=='Deployment');pod=deploy['spec']['template']['spec']
  self.assertFalse(pod['automountServiceAccountToken']);self.assertFalse(pod.get('hostNetwork',False))
  container=pod['containers'][0];self.assertNotIn('nvidia.com/gpu',container['resources']['limits']);self.assertTrue(container['securityContext']['readOnlyRootFilesystem'])
  service=next(x for x in docs if x['kind']=='Service');self.assertEqual(service['spec']['type'],'ClusterIP')
  policy=next(x for x in docs if x['kind']=='NetworkPolicy')['spec'];self.assertEqual(policy['ingress'][0]['from'],[{'namespaceSelector':{'matchLabels':{'kubernetes.io/metadata.name':'platform-system'}},'podSelector':{'matchLabels':{'app':'home-nexus'}}}])
  self.assertIn('192.168.0.0/16',policy['egress'][1]['to'][0]['ipBlock']['except'])
 def test_mutable_image_excessive_budget_and_nonlocal_forward_rejected(self):
  for key,value in [('image','ollama:latest'),('memoryMiB',10000),('cpuMillis',True),('context',32768),('modelDigest','short')]:
   with self.subTest(key=key):
    c=config();c[key]=value
    with self.assertRaises(ValueError):m.validate(c)
  for endpoint in ['http://192.0.2.1:11434','http://user:pass@127.0.0.1:11434','http://127.0.0.1:11434/path','http://localhost:11434']:
   with self.assertRaises(ValueError):m.local_endpoint(endpoint)
 def test_real_http_exercise_checks_digest_before_generation_and_reports_cpu(self):
  state={'digest':'2'*64,'gpu':0,'calls':[]}
  class Handler(BaseHTTPRequestHandler):
   def log_message(self,*args):pass
   def handle_request(self):
    state['calls'].append(self.path)
    if self.command=='POST':json.loads(self.rfile.read(int(self.headers['Content-Length'])))
    if self.path=='/api/tags':value={'models':[{'name':'qwen3:0.6b','digest':state['digest']}]}
    elif self.path=='/api/ps':value={'models':[{'digest':'2'*64,'size_vram':state['gpu'],'size':123}]}
    elif self.path=='/api/generate':value={'done':True,'response':'READY','eval_count':3,'eval_duration':1000000000}
    else:raise AssertionError(self.path)
    data=json.dumps(value).encode();self.send_response(200);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
   do_GET=handle_request;do_POST=handle_request
  server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
  try:
   endpoint='http://127.0.0.1:'+str(server.server_port)
   result=m.exercise(config(),endpoint);self.assertEqual(len(result['observations']),2);self.assertEqual(result['gpuBytes'],0)
   state['calls'].clear();state['digest']='3'*64
   with self.assertRaisesRegex(ValueError,'differs'):m.exercise(config(),endpoint)
   self.assertNotIn('/api/generate',state['calls'])
   state['digest']='2'*64;state['gpu']=100
   with self.assertRaisesRegex(ValueError,'CPU-only'):m.exercise(config(),endpoint)
  finally:server.shutdown();server.server_close();thread.join()
if __name__=='__main__':unittest.main()
