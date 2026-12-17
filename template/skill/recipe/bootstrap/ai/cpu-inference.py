"""Render a bounded private CPU Ollama profile and exercise it through a local forward.

No live deployment or download occurs during render. Prepare explicitly downloads
the selected model; verify refuses a different digest or observed GPU allocation.
"""
import argparse
import ipaddress
import json
from pathlib import Path
import re
import time
import urllib.request
from urllib.parse import urlsplit


def label(value):
    if not isinstance(value,str) or not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',value):
        raise ValueError('Expected a Kubernetes DNS label')
    return value


def validate(value):
    required={'schema','node','image','model','modelDigest','memoryMiB','cpuMillis','context','storageGiB','clients'}
    if not isinstance(value,dict) or set(value)!=required or value['schema']!=1:raise ValueError('Unexpected CPU profile fields/schema')
    label(value['node'])
    if not re.fullmatch(r'[a-z0-9][a-z0-9./:_-]*@sha256:[0-9a-f]{64}',value['image']):raise ValueError('Pin the runtime image by SHA256 digest')
    if not re.fullmatch(r'[a-z0-9][a-z0-9/._-]*:[a-z0-9._-]+',value['model']):raise ValueError('Select an explicit model tag')
    if not re.fullmatch(r'[0-9a-f]{64}',value['modelDigest']):raise ValueError('Select the full model manifest SHA256')
    for key,low,high in [('memoryMiB',1024,4096),('cpuMillis',250,2000),('context',256,4096),('storageGiB',1,32)]:
        if type(value[key]) is not int or not low<=value[key]<=high:raise ValueError('CPU profile budget out of range: '+key)
    if not isinstance(value['clients'],list) or not value['clients']:raise ValueError('Select at least one explicitly scoped consumer')
    for client in value['clients']:
        if not isinstance(client,dict) or set(client)!={'namespace','app'}:raise ValueError('Expected namespace/app consumer pairs')
        label(client['namespace']);label(client['app'])
    return value


def build(value):
    c=validate(value);ns='home-ai';name='cpu-inference';labels={'app':name}
    def obj(kind,spec,api='v1'):
        return {'apiVersion':api,'kind':kind,'metadata':{'name':name,'namespace':ns},'spec':spec}
    env={'OLLAMA_HOST':'0.0.0.0:11434','OLLAMA_MODELS':'/models','HOME':'/tmp',
         'CUDA_VISIBLE_DEVICES':'-1','ROCR_VISIBLE_DEVICES':'-1','OLLAMA_NUM_PARALLEL':'1',
         'OLLAMA_MAX_LOADED_MODELS':'1','OLLAMA_CONTEXT_LENGTH':str(c['context']),
         'OLLAMA_KEEP_ALIVE':'2m','OLLAMA_MAX_QUEUE':'2'}
    container={'name':'runtime','image':c['image'],'env':[{'name':k,'value':v} for k,v in env.items()],
       'ports':[{'containerPort':11434}],
       'resources':{'requests':{'cpu':'250m','memory':'512Mi'},'limits':{'cpu':str(c['cpuMillis'])+'m','memory':str(c['memoryMiB'])+'Mi'}},
       'securityContext':{'runAsNonRoot':True,'runAsUser':1000,'runAsGroup':1000,'readOnlyRootFilesystem':True,
           'allowPrivilegeEscalation':False,'capabilities':{'drop':['ALL']},'seccompProfile':{'type':'RuntimeDefault'}},
       'volumeMounts':[{'name':'models','mountPath':'/models'},{'name':'tmp','mountPath':'/tmp'}],
       'readinessProbe':{'httpGet':{'path':'/api/version','port':11434},'periodSeconds':5},
       'startupProbe':{'httpGet':{'path':'/api/version','port':11434},'failureThreshold':60,'periodSeconds':5}}
    peers=[{'namespaceSelector':{'matchLabels':{'kubernetes.io/metadata.name':p['namespace']}},
            'podSelector':{'matchLabels':{'app':p['app']}}} for p in c['clients']]
    private=['0.0.0.0/8','10.0.0.0/8','100.64.0.0/10','127.0.0.0/8','169.254.0.0/16',
             '172.16.0.0/12','192.168.0.0/16','224.0.0.0/4','240.0.0.0/4']
    policy={'podSelector':{'matchLabels':labels},'policyTypes':['Ingress','Egress'],
        'ingress':[{'from':peers,'ports':[{'protocol':'TCP','port':11434}]}],
        'egress':[{'to':[{'namespaceSelector':{'matchLabels':{'kubernetes.io/metadata.name':'kube-system'}},
                        'podSelector':{'matchLabels':{'k8s-app':'kube-dns'}}}],
                   'ports':[{'protocol':'UDP','port':53},{'protocol':'TCP','port':53}]},
                  {'to':[{'ipBlock':{'cidr':'0.0.0.0/0','except':private}}],
                   'ports':[{'protocol':'TCP','port':443}]}]}
    return {'apiVersion':'v1','kind':'List','items':[
        {'apiVersion':'v1','kind':'Namespace','metadata':{'name':ns}},
        obj('PersistentVolumeClaim',{'accessModes':['ReadWriteOnce'],'storageClassName':'local-path',
             'resources':{'requests':{'storage':str(c['storageGiB'])+'Gi'}}}),
        obj('Deployment',{'replicas':1,'strategy':{'type':'Recreate'},'selector':{'matchLabels':labels},
            'template':{'metadata':{'labels':labels},'spec':{'automountServiceAccountToken':False,
             'nodeSelector':{'kubernetes.io/hostname':c['node']},'securityContext':{'fsGroup':1000},
             'containers':[container],'volumes':[{'name':'models','persistentVolumeClaim':{'claimName':name}},
                {'name':'tmp','emptyDir':{'sizeLimit':'128Mi'}}]}}},'apps/v1'),
        obj('Service',{'type':'ClusterIP','selector':labels,'ports':[{'port':11434,'targetPort':11434}]}),
        obj('NetworkPolicy',policy,'networking.k8s.io/v1')]}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise ValueError('Runtime endpoint redirected; no credentials or requests forwarded')


def local_endpoint(value):
    p=urlsplit(value)
    if p.scheme!='http' or p.username or p.password or p.query or p.fragment or p.path not in ('','/'):
        raise ValueError('Use an HTTP loopback port-forward endpoint, with no credentials or path')
    try:address=ipaddress.ip_address(p.hostname)
    except ValueError:raise ValueError('Use a numeric loopback address') from None
    if not address.is_loopback or not p.port:raise ValueError('Use a loopback address with explicit forwarded port')
    return value.rstrip('/')


def exercise(c,endpoint,prepare=False):
    c=validate(c);endpoint=local_endpoint(endpoint)
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def request(path,payload=None,timeout=120):
        data=json.dumps(payload).encode() if payload is not None else None
        req=urllib.request.Request(endpoint+path,data=data,headers={'Content-Type':'application/json'})
        with opener.open(req,timeout=timeout) as response:
            raw=response.read(1048577)
            if len(raw)>1048576:raise ValueError('Runtime response exceeded the limit')
            return json.loads(raw)
    def selected():return next((m for m in request('/api/tags').get('models',[]) if m.get('name')==c['model']),None)
    model=selected()
    if model is not None and model.get('digest')!=c['modelDigest']:raise ValueError('Installed model differs from the selected digest; no inference attempted')
    if model is None and prepare:
        request('/api/pull',{'model':c['model'],'stream':False},timeout=600)
        model=selected()
    if model is None or model.get('digest')!=c['modelDigest']:raise ValueError('Selected model/digest unavailable; prepare the pinned model before inference')
    observations=[]
    for _ in range(2):
        start=time.monotonic()
        result=request('/api/generate',{'model':c['model'],'prompt':'Reply with the single word READY.',
            'think':False,'stream':False,'options':{'num_ctx':c['context'],'num_predict':32,'temperature':0,'num_gpu':0}})
        if not result.get('done') or not isinstance(result.get('response'),str) or not result['response'].strip():raise ValueError('Model returned no completed answer')
        observations.append({'seconds':round(time.monotonic()-start,3),'outputTokens':result.get('eval_count'),
            'tokensPerSecond':round(result['eval_count']*1e9/result['eval_duration'],2) if result.get('eval_duration') and result.get('eval_count') else None})
    loaded=next((m for m in request('/api/ps').get('models',[]) if m.get('digest')==c['modelDigest']),None)
    if loaded is None or loaded.get('size_vram')!=0:raise ValueError('CPU-only allocation was not established')
    return {'model':c['model'],'digest':c['modelDigest'],'observations':observations,
            'runtimeReportedModelBytes':loaded.get('size'),'gpuBytes':0,
            'limit':'Inference smoke test only; verify process/pod memory, restarts and the selected consumer separately.'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['render','prepare','verify'])
    p.add_argument('--config',type=Path,required=True);p.add_argument('--endpoint')
    a=p.parse_args()
    try:
        config=validate(json.loads(a.config.read_text()))
        if a.action=='render':print(json.dumps(build(config)))
        else:
            if not a.endpoint:p.error('Provide the explicitly forwarded runtime endpoint')
            print(json.dumps(exercise(config,a.endpoint,a.action=='prepare')))
    except (ValueError,OSError) as error:p.exit(1,'CPU inference profile failed: '+str(error)+'\n')
