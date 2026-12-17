"""Create/reconcile an Editor and verify native authentication before LAN exposure."""
import base64
import json
from pathlib import Path
import subprocess
import urllib.request
import urllib.error
import secrets
from grafana_defaults import ensure_home

credentials=json.loads(Path('/etc/nail-soup-observability/credentials.json').read_text())
service=json.loads(subprocess.check_output(['k3s','kubectl','-n','home-observability','get','service','grafana','-o','json']))
base='http://'+service['spec']['clusterIP']+':3000'


def api(path,body=None,method=None,operator=False,anonymous=False):
    headers={'Content-Type':'application/json'}
    if not anonymous:
        pair=('operator:'+credentials['operator_password']) if operator else ('admin:'+credentials['admin_password'])
        headers['Authorization']='Basic '+base64.b64encode(pair.encode()).decode()
    req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers,method=method)
    with urllib.request.urlopen(req,timeout=15) as response:return json.load(response)


try:
    api('/api/datasources',anonymous=True)
    raise SystemExit('Anonymous datasource access is still enabled; refusing LAN publication.')
except urllib.error.HTTPError as error:
    assert error.code==401
try:api('/api/user')
except urllib.error.HTTPError as error:
    if error.code!=401 or Path('/etc/nail-soup-observability/admin-enrolled').exists():raise
    # Existing private installation may have initialized an admin before native
    # login was configured. Enroll the operator-approved recovery credential once.
    subprocess.run(['k3s','kubectl','-n','home-observability','exec','-i','deployment/grafana','--',
        'grafana','cli','--homepath','/usr/share/grafana','--config','/etc/service/config.yaml',
        '--configOverrides','cfg:default.paths.data=/data','admin','reset-admin-password','--password-from-stdin'],
        input=credentials['admin_password'].encode(),capture_output=True,check=True,timeout=60)
    assert api('/api/user')['login']=='admin'
Path('/etc/nail-soup-observability/admin-enrolled').touch(mode=0o600)
try:user=api('/api/users/lookup?loginOrEmail=operator')
except urllib.error.HTTPError as error:
    if error.code!=404:raise
    user=api('/api/admin/users',{'name':'Home operator','login':'operator','email':'operator@home.arpa','password':credentials['operator_password']})
uid=user['id']
api('/api/org/users/'+str(uid),{'role':'Editor'},method='PATCH')
assert api('/api/user',operator=True)['login']=='operator'
# Verify actual dashboard writes with an isolated disposable dashboard.
test_uid='home-access-'+secrets.token_hex(6)
result=api('/api/dashboards/db',{'dashboard':{'id':None,'uid':test_uid,'title':'Access acceptance check','schemaVersion':39,'panels':[]},'overwrite':False},operator=True)
assert result['status']=='success'
api('/api/dashboards/uid/'+test_uid,method='DELETE',operator=True)
ensure_home(api)
print('Anonymous datasource access denied; operator Editor login and dashboard create/delete verified. No credential values displayed.')
