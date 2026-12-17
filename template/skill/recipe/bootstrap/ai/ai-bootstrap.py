"""Issue separate inference-only gateway keys over verified LAN HTTPS."""
import json, pathlib, ssl, urllib.request
from site_endpoints import endpoints

root = pathlib.Path(__file__).resolve().parents[2]
directory = root / '.local/ai-gateway'
path = directory / 'credentials.json'
credentials = json.loads(path.read_text())
config = json.loads((root / 'config/ai-gateway.json').read_text())
models = [b['name'] + '-' + m['alias'] for b in config['ai_backends'] for m in b['models']]
context = ssl.create_default_context(cafile=str(root / '.local/site-ca/root-ca.crt'))
urls = endpoints(config)
base = urls['gateway']
for name in ['webui', 'coding']:
    field = name + '_api_key'
    if field in credentials:
        request = urllib.request.Request(base + '/v1/models', headers={'Authorization': 'Bearer ' + credentials[field]})
        with urllib.request.urlopen(request, context=context, timeout=15) as response:
            assert response.status == 200
        request = urllib.request.Request(base + '/key/update', data=json.dumps({
            'key': credentials[field], 'models': models}).encode(), headers={
            'Authorization': 'Bearer ' + credentials['master_key'], 'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, context=context, timeout=30) as response:
            assert response.status == 200
        continue
    body = {'models': models, 'key_alias': 'home-' + name,
            'max_parallel_requests': 2, 'rpm_limit': 60,
            'metadata': {'owner': 'platform', 'application': name}}
    request = urllib.request.Request(base + '/key/generate',
        data=json.dumps(body).encode(), headers={
            'Authorization': 'Bearer ' + credentials['master_key'], 'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, context=context, timeout=30) as response:
        result = json.load(response)
    credentials[field] = result['key']
    temporary = path.with_suffix('.tmp')
    temporary.touch(mode=0o600)
    temporary.write_text(json.dumps(credentials, indent=2) + '\n')
    temporary.replace(path)
print('Separate scoped WebUI and coding keys are ready; values retained only in protected storage.')
