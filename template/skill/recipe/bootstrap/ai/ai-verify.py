"""Bounded live gateway integration checks; never print credentials or user conversations."""
import datetime, json, pathlib, ssl, time, urllib.request, urllib.error
from site_endpoints import endpoints

root = pathlib.Path(__file__).resolve().parents[2]
directory = root / '.local/ai-gateway'
credentials = json.loads((directory / 'credentials.json').read_text())
config = json.loads((root / 'config/ai-gateway.json').read_text())
expected_models = {b['name']+'-'+m['alias'] for b in config['ai_backends'] for m in b['models']}
chat_models = {b['name']+'-'+m['alias']: m for b in config['ai_backends'] for m in b['models'] if not m.get('embedding',False)}
expected_chat = {b['name']+'-'+m['alias'] for b in config['ai_backends'] for m in b['models'] if not m.get('embedding',False)}
context = ssl.create_default_context(cafile=str(root / '.local/site-ca/root-ca.crt'))
urls = endpoints(config)
base = urls['gateway']
key = credentials['coding_api_key']
results = {'checkedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'tests': []}
def request(path, body=None, token=key, origin=base):
    headers = {'Content-Type': 'application/json'}
    if token: headers['Authorization'] = 'Bearer ' + token
    return urllib.request.urlopen(urllib.request.Request(origin + path,
        data=json.dumps(body).encode() if body is not None else None, headers=headers), context=context, timeout=180)
def passed(name, **details):
    results['tests'].append({'test': name, 'passed': True, **details})
    (directory / 'acceptance.json').write_text(json.dumps(results, indent=2) + '\n')
    print(name + ': passed', flush=True)
with request('/v1/models') as response:
    models = json.load(response)['data']
assert {m['id'] for m in models} == expected_models and all('cloud' not in m['id'] for m in models)
passed('authenticated model catalogue', count=len(models))
for path,body,token in [('/v1/models', None, None),('/key/generate', {'models':[]}, key)]:
    try:
        request(path,body,token)
        raise AssertionError('Request unexpectedly authorized: '+path)
    except urllib.error.HTTPError as error:
        assert error.code in [401,403], error.code
        passed('access boundary '+path, status=error.code)
for model in sorted(expected_chat):
    start=time.monotonic()
    body={'model':model,'messages':[{'role':'user','content':'Reply with exactly GATEWAY_OK.'}],
          'max_tokens':512,'stream':True}
    chunks=[]
    with request('/chat/completions',body) as response:
        assert 'text/event-stream' in response.headers['Content-Type']
        for line in response:
            line=line.decode().strip()
            if not line.startswith('data: ') or line=='data: [DONE]': continue
            data=json.loads(line[6:])
            if 'error' in data: raise AssertionError('Stream returned an error')
            for choice in data.get('choices',[]):
                chunks.append(choice.get('delta',{}).get('content') or '')
    assert 'GATEWAY_OK' in ''.join(chunks), 'No expected streamed content for '+model
    passed('stream '+model, elapsedSeconds=round(time.monotonic()-start,1))
for model in sorted(name for name, cfg in chat_models.items() if cfg.get('supports_function_calling')):
    messages=[{'role':'user','content':'Use the get_gateway_status tool with target="test". After receiving its result, report its status in one short sentence.'}]
    tools=[{'type':'function','function':{'name':'get_gateway_status','description':'Get gateway status for a target.',
        'parameters':{'type':'object','properties':{'target':{'type':'string'}},'required':['target']}}}]
    body={'model':model,'messages':messages,'tools':tools,'max_tokens':768}
    with request('/chat/completions',body) as response: result=json.load(response)
    message=result['choices'][0]['message']
    calls=message.get('tool_calls') or []
    assert len(calls)==1 and calls[0]['function']['name']=='get_gateway_status', 'Missing native tool call for '+model
    assert json.loads(calls[0]['function']['arguments'])['target']=='test'
    messages.append(message)
    messages.append({'role':'tool','tool_call_id':calls[0]['id'],'content':'{"status":"ready","target":"test"}'})
    body['messages']=messages
    with request('/chat/completions',body) as response: result=json.load(response)
    assert 'ready' in (result['choices'][0]['message'].get('content') or '').lower()
    passed('tool roundtrip '+model)
with request('/api/v1/auths/signin',{'email':config['ai_chat_admin_email'],'password':credentials['chat_password']},None,urls['chat']) as response:
    auth=json.load(response)
assert auth['role']=='admin'
with request('/api/models',None,auth['token'],urls['chat']) as response:
    models=json.load(response)
assert {model['id'] for model in models.get('data',[])} == expected_chat
assert all('embed' not in model['id'] for model in models['data'])
passed('Open WebUI authenticated model discovery')
with request('/api/chat/completions', {
    'model':sorted(expected_chat)[0], 'messages':[{'role':'user','content':'Reply with exactly WEBUI_OK.'}],
    'stream':False,'max_tokens':512}, auth['token'], urls['chat']) as response:
    result=json.load(response)
assert 'WEBUI_OK' in result['choices'][0]['message']['content']
passed('Open WebUI end-to-end chat')
print('Integration checks passed. This is not a quality benchmark.',flush=True)
