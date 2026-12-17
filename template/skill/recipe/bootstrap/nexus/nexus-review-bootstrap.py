"""Issue/reconcile one inference-only reviewer key; never print its value."""
import json
from pathlib import Path
import ssl
import urllib.request

root=Path(__file__).resolve().parents[2]
settings=json.loads((root/'config/nexus-review.json').read_text())
if not settings.get('model') or not settings.get('gateway','').startswith('https://'):
    raise ValueError('Explicit review model and HTTPS gateway are required')
path=root/'.local/ai-gateway/credentials.json'
credentials=json.loads(path.read_text())
review_path=root/'.local/nexus-review/credential.json'
review_path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
context=ssl.create_default_context(cafile=str(root/'.local/site-ca/root-ca.crt'))
review_credentials=json.loads(review_path.read_text()) if review_path.exists() else {}
body={'models':[settings['model']],'key_alias':'home-nexus-review','max_parallel_requests':1,'rpm_limit':2,
      'metadata':{'owner':'platform','application':'nexus-overview-review'}}
if 'api_key' in review_credentials:body['key']=review_credentials['api_key']
req=urllib.request.Request(settings['gateway'].rstrip('/')+'/key/'+('update' if 'api_key' in review_credentials else 'generate'),
    data=json.dumps(body).encode(),headers={'Authorization':'Bearer '+credentials['master_key'],'Content-Type':'application/json'})
with urllib.request.urlopen(req,context=context,timeout=30) as response:result=json.load(response)
if 'api_key' not in review_credentials:review_credentials['api_key']=result['key']
temporary=review_path.with_suffix('.tmp');temporary.touch(mode=0o600);temporary.write_text(json.dumps(review_credentials,indent=2)+'\n');temporary.replace(review_path)
print('Scoped inference-only review key ready in its separate protected, reissuable record.')
