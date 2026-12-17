import json,pathlib,ssl,time,urllib.request,urllib.error
from site_endpoints import endpoints
root=pathlib.Path(__file__).resolve().parents[2]
creds=json.loads((root/'.local/ai-gateway/credentials.json').read_text())
context=ssl.create_default_context(cafile=str(root/'.local/site-ca/root-ca.crt'))
config=json.loads((root/'config/ai-gateway.json').read_text())
urls=endpoints(config)
model=config['ai_gpu_model_id']
base=urls['gateway']
def req(path,body=None,token=creds['coding_api_key'],origin=base):
    headers={'Content-Type':'application/json'}
    if token:headers['Authorization']='Bearer '+token
    return urllib.request.urlopen(urllib.request.Request(origin+path,data=json.dumps(body).encode() if body is not None else None,headers=headers),context=context,timeout=60)
report={'model':model,'context':json.loads((root/'config/gpu-inference.json').read_text())['gpu_inference_context'],'thinking':False,'warmRequests':[]}
def save(): (root/'.local/ai-gateway/gpu-chat-acceptance.json').write_text(json.dumps(report,indent=2)+'\n')
with req('/v1/models') as r:assert model in {m['id'] for m in json.load(r)['data']}
for n in range(3):
    prompt=['Reply with exactly QUICK_OK.','In one sentence, what is a Kubernetes pod?','Vad betyder ordet hej på engelska? Svara kort.'][n]
    start=time.monotonic(); first=None; output=[]; reasoning=[]; chunks=0
    with req('/v1/chat/completions',{'model':model,'messages':[{'role':'user','content':prompt}], 'max_tokens':128,'stream':True}) as r:
        for line in r:
            line=line.decode().strip()
            if not line.startswith('data: ') or line=='data: [DONE]':continue
            data=json.loads(line[6:])
            assert 'error' not in data, 'Stream returned an error'
            for choice in data.get('choices',[]):
                delta=choice.get('delta',{})
                if delta.get('reasoning_content'):reasoning.append(delta['reasoning_content'])
                if delta.get('content'):
                    if first is None:first=time.monotonic()-start
                    output.append(delta['content']);chunks+=1
    assert output and not reasoning, 'Expected a direct non-thinking reply'
    if n==0:assert 'QUICK_OK' in ''.join(output)
    report['warmRequests'].append({'ttftSeconds':round(first,3),'totalSeconds':round(time.monotonic()-start,3),'contentChunks':chunks})
    save()
    print('Warm request',n+1,report['warmRequests'][-1],flush=True)
messages=[{'role':'user','content':'Call the get_status tool with target="test". Do not guess its result.'}]
tools=[{'type':'function','function':{'name':'get_status','description':'Get a status for a target.','parameters':{'type':'object','properties':{'target':{'type':'string'}},'required':['target']}}}]
try:
    with req('/v1/chat/completions',{'model':model,'messages':messages,'tools':tools,'max_tokens':256}) as r:data=json.load(r)
    calls=data['choices'][0]['message'].get('tool_calls') or []
    assert calls and calls[0]['function']['name']=='get_status'
    assert json.loads(calls[0]['function']['arguments'])['target']=='test'
    report['nativeToolCall']=True
except urllib.error.HTTPError as error:
    report['nativeToolCall']={'passed':False,'status':error.code}
    print('Optional tool-call check failed, HTTP',error.code,flush=True)
save()
with req('/api/v1/auths/signin',{'email':config['ai_chat_admin_email'],'password':creds['chat_password']},None,urls['chat']) as r:token=json.load(r)['token']
with req('/api/models',token=token,origin=urls['chat']) as r:
    assert model in {m['id'] for m in json.load(r)['data']}
with req('/api/chat/completions',{'model':model,'messages':[{'role':'user','content':'Reply with exactly WEBUI_QUICK_OK.'}],'stream':False,'max_tokens':128},token,urls['chat']) as r:
    assert 'WEBUI_QUICK_OK' in json.load(r)['choices'][0]['message']['content']
report['webuiChat']=True
save()
print('Quick gateway, non-thinking streams and WebUI chat passed; optional tool result recorded separately.',flush=True)
