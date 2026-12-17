"""Persist projected observations; build hourly packets; review through scoped LiteLLM.

Runs on the controller node, separately from the read-only LAN nexus process.
No raw logs, Secret bodies, prompts or model responses are printed to the journal.
"""
import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import ssl
import subprocess
import time
import urllib.request
import urllib.parse
import observability
import service_errors

ROOT = Path(os.environ.get('REVIEW_STATE', '/var/lib/nail-soup-review'))
PUBLIC = Path(os.environ.get('REVIEW_PUBLIC', '/var/lib/nail-soup-observer'))
CONFIG = Path(os.environ.get('REVIEW_CONFIG', '/etc/nail-soup-review/config.json'))
PROMPT = Path(__file__).with_name('review_prompt.txt')
CURRENT_PHASE='startup'


def progress(stage):
    global CURRENT_PHASE
    CURRENT_PHASE=stage
    atomic(PUBLIC/'review-status.json',{'lastAttemptAt':now(),'state':'running','stage':stage,'ok':None},0o644)


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def atomic(path, value, mode=0o600):
    tmp = path.with_suffix('.tmp')
    with tmp.open('w') as stream:
        os.chmod(tmp, mode)
        json.dump(value, stream, ensure_ascii=False)
    tmp.replace(path)


def connect():
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(ROOT/'history.sqlite3', timeout=20)
    db.execute('PRAGMA journal_mode=WAL')
    db.executescript('''
      CREATE TABLE IF NOT EXISTS samples(at TEXT PRIMARY KEY, body TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS changes(id TEXT PRIMARY KEY, at TEXT NOT NULL, kind TEXT NOT NULL, body TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, firstAt TEXT, lastAt TEXT, count INTEGER, body TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS audits(id TEXT PRIMARY KEY, at TEXT NOT NULL, body TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS inventories(source TEXT PRIMARY KEY, at TEXT, body TEXT);
      CREATE TABLE IF NOT EXISTS packets(id TEXT PRIMARY KEY, at TEXT, body TEXT);
      CREATE TABLE IF NOT EXISTS reviews(id TEXT PRIMARY KEY, at TEXT, body TEXT);
    ''')
    return db


def fetch(url, config, payload=None, key=None):
    headers = {'Content-Type':'application/json'}
    if key:
        headers['Authorization'] = 'Bearer '+key
    req = urllib.request.Request(url, data=json.dumps(payload).encode() if payload is not None else None, headers=headers)
    with urllib.request.urlopen(req, context=ssl.create_default_context(cafile=config['ca']), timeout=180 if payload else 25) as response:
        return json.load(response)


def trace_review(started_ns, result):
    trace_id=secrets.token_hex(16)
    try:
        endpoints=json.loads(Path('/etc/nail-soup-review/telemetry-relay.json').read_text())['services']
        body={'resourceSpans':[{'resource':{'attributes':[{'key':'service.name','value':{'stringValue':'home-nexus-review'}}]},
          'scopeSpans':[{'scope':{'name':'nail-soup-review'},'spans':[{'traceId':trace_id,'spanId':secrets.token_hex(8),
            'name':'overview.review','kind':1,'startTimeUnixNano':str(started_ns),'endTimeUnixNano':str(time.time_ns()),
            'attributes':[{'key':'review.report_id','value':{'stringValue':result['reportId']}},
                          {'key':'gen_ai.request.model','value':{'stringValue':result['model']}}],'status':{'code':1}}]}]}]}
        request=urllib.request.Request('http://'+endpoints['tempo']+':4318/v1/traces',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(request,timeout=5) as response:
            if response.status==200:return trace_id
    except Exception:
        pass
    return None


def kube(resource, metadata=False):
    if metadata:
        # Metadata-only content negotiation. Do not request or process Secret bodies.
        # kubectl proxy is unnecessary: use kubeconfig's local client certificate through Python.
        script = "import json,ssl,urllib.request; c=ssl.create_default_context(cafile='/var/lib/rancher/k3s/server/tls/server-ca.crt'); c.load_cert_chain('/var/lib/rancher/k3s/server/tls/client-admin.crt','/var/lib/rancher/k3s/server/tls/client-admin.key'); r=urllib.request.Request('https://127.0.0.1:6443"+resource+"',headers={'Accept':'application/json;as=PartialObjectMetadataList;g=meta.k8s.io;v=v1'}); print(urllib.request.urlopen(r,context=c,timeout=10).read().decode())"
        response=json.loads(subprocess.check_output(['python3','-c',script], timeout=15))
        if response.get('kind')!='PartialObjectMetadataList':raise ValueError('Metadata-only response required')
        return response['items']
    return json.loads(subprocess.check_output(['k3s','kubectl','get',resource,'-A','-o','json'], timeout=20))['items']


def identity(row):
    m = row.get('metadata', {})
    return m.get('namespace','')+'/'+m.get('name','')


def inventory(db, source, values, stamp):
    previous = db.execute('SELECT at,body FROM inventories WHERE source=?', (source,)).fetchone()
    changes = []
    if previous:
        old = json.loads(previous[1])
        for key in sorted(old.keys() | values.keys()):
            if old.get(key) != values.get(key):
                change = {'source':source, 'resource':key, 'before':old.get(key), 'after':values.get(key),
                          'observedBetween':[previous[0], stamp], 'actor':'unknown; snapshot difference, not attribution'}
                cid = 'C-'+hashlib.sha256(json.dumps(change,sort_keys=True).encode()).hexdigest()[:16]
                db.execute('INSERT OR IGNORE INTO changes VALUES (?,?,?,?)', (cid,stamp,source,json.dumps(change)))
                changes.append(cid)
    db.execute('INSERT OR REPLACE INTO inventories VALUES (?,?,?)', (source,stamp,json.dumps(values,sort_keys=True)))
    return changes


def ingest_events(db, rows, stamp):
    for e in rows:
        m = e.get('metadata', {})
        uid = m.get('uid')
        if not uid:
            continue
        obj = e.get('involvedObject', {})
        body = {'type':e.get('type'), 'reason':e.get('reason'), 'resource':obj.get('kind','')+'/'+obj.get('namespace','')+'/'+obj.get('name',''),
                'message':sanitize(e.get('message',''))[:1000], 'source':e.get('reportingComponent') or e.get('source',{}).get('component')}
        count = (e.get('series') or {}).get('count') or e.get('count') or 1
        first = e.get('firstTimestamp') or e.get('eventTime') or m.get('creationTimestamp') or stamp
        last = (e.get('series') or {}).get('lastObservedTime') or e.get('lastTimestamp') or e.get('eventTime') or first
        db.execute('INSERT INTO events VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET lastAt=excluded.lastAt,count=MAX(count,excluded.count),body=excluded.body',
                   ('E-'+uid,first,last,count,json.dumps(body)))


def sanitize(value):
    # Defense in depth for free text. Report never includes raw journals or Secret data.
    value = re.sub(r'(?i)(bearer\s+|(?:password|token|api[_-]?key|secret)\s*[=:]\s*)[^\s,;]+', r'\1[REDACTED]', str(value))
    return re.sub(r'https?://\S+', '[URL omitted]', value)


def ingest_audit(db, directory=Path('/var/log/nail-soup')):
    # Rotated files are small, deduplicated by auditID. Bodies were never logged.
    for path in sorted(directory.glob('audit*.log')):
        with path.open(errors='replace') as stream:
            for line in stream:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                obj = row.get('objectRef', {})
                if row.get('stage') != 'ResponseComplete' or row.get('verb') not in ('create','update','patch','delete','deletecollection'):
                    continue
                body = {'verb':row['verb'], 'resource':obj.get('resource'), 'namespace':obj.get('namespace'), 'name':obj.get('name'),
                        'subresource':obj.get('subresource'), 'actor':row.get('user',{}).get('username'),
                        'statusCode':row.get('responseStatus',{}).get('code'), 'level':row.get('level'), 'source':'Kubernetes Metadata audit'}
                if row.get('auditID'):
                    db.execute('INSERT OR IGNORE INTO audits VALUES (?,?,?)',('A-'+row['auditID'],row.get('stageTimestamp') or now(),json.dumps(body)))


def collect(config):
    db = connect()
    stamp = now()
    # Host-owned collector uses the existing management route, never an anonymous
    # LAN bypass or a human session. The model still receives no execution tools.
    snapshot = json.loads(subprocess.check_output(['k3s','kubectl','-n','platform-system',
        'exec','deployment/home-nexus','-c','nexus','--','python3','-c',
        "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8090/api/snapshot',timeout=10).read().decode())"],timeout=30))
    # Deliberately exclude prior agent summaries and report text from samples.
    snapshot.pop('briefing',None)
    snapshot.pop('review',None)
    # The timeline is derived from these samples. Do not retain it every minute.
    snapshot.pop('observability',None)
    security=snapshot.get('security',{})
    snapshot['security'] = {k:v for k,v in security.items() if k in ('generatedAt','counts','scope')}
    snapshot['security']['unresolvedAssessmentFindings']=[{k:w.get(k) for k in ('id','component','node','assessment','status','installed','available','blocker')}
                                           for w in security.get('workItems',[]) if w.get('status')!='closed' and w.get('assessment')!='current']
    snapshot['security']['workflowOpenCount']=sum(w.get('status')!='closed' for w in security.get('workItems',[]))
    snapshot['security']['workflowMeaning']='An open workflow row with a current assessment is not a security finding. Only unresolved assessment findings are detailed here.'
    snapshot['security']['closedWorkItemCount']=sum(w.get('status')=='closed' for w in security.get('workItems',[]))
    coverage = {}
    sources = {
        'events':lambda:ingest_events(db,kube('events'),stamp),
        'rbac':lambda:inventory(db,'rbac', {kind+'/'+identity(x):{k:x.get(k) for k in ('rules','roleRef','subjects') if k in x}
                     for kind in ('roles','clusterroles','rolebindings','clusterrolebindings') for x in kube(kind)},stamp),
        'secret-metadata':lambda:inventory(db,'secret-metadata',{identity(x):{'uid':x['metadata']['uid'],'resourceVersion':x['metadata']['resourceVersion']}
                     for x in kube('/api/v1/secrets',True)},stamp),
        'serviceaccounts':lambda:inventory(db,'serviceaccounts',{identity(x):{'uid':x['metadata']['uid'], 'automountServiceAccountToken':x.get('automountServiceAccountToken')}
                     for x in kube('serviceaccounts')},stamp),
        'audit':lambda:ingest_audit(db),
    }
    for source, fn in sources.items():
        try:
            fn()
            coverage[source]={'ok':True,'observedAt':stamp}
        except Exception as exc:
            coverage[source]={'ok':False,'error':type(exc).__name__}
    audit_path=Path('/var/log/nail-soup/audit.log')
    if not audit_path.exists():coverage['audit']={'ok':False,'error':'Audit file absent; collection not established'}
    try:
        backup=json.loads((PUBLIC/'operations-backup.json').read_text())
        backup['fresh']=time.time()-dt.datetime.fromisoformat(backup['completedAt']).timestamp()<36*3600
        snapshot['operationsBackup']=backup
    except (OSError,ValueError):
        snapshot['operationsBackup']={'status':'No verified operations backup receipt'}
    try:
        endpoints=json.loads(Path('/etc/nail-soup-review/telemetry-relay.json').read_text())['services']
        checks={}
        for name,port in [('loki',3100),('mimir',9009),('tempo',3200),('grafana',3000)]:
            try:
                path='/api/health' if name=='grafana' else '/ready'
                with urllib.request.urlopen('http://'+endpoints[name]+':'+str(port)+path,timeout=3) as response:
                    checks[name]={'ready':response.status==200,'observedAt':stamp}
            except Exception:checks[name]={'ready':False,'observedAt':stamp}
        query=urllib.parse.urlencode({'query':'time() - max by(node) (timestamp(node_uname_info))'})
        with urllib.request.urlopen('http://'+endpoints['mimir']+':9009/prometheus/api/v1/query?'+query,timeout=5) as response:
            metrics=json.load(response)
        ages={r['metric']['node']:round(float(r['value'][1])) for r in metrics['data']['result']}
        snapshot['telemetry']={'receivers':checks,'nodeMetricAgeSeconds':ages,
             'nodeMetricsFresh':all(n in ages and ages[n]<180 for n in config['expectedNodes']),
             'coverage':'Receiver readiness and observed metric delivery; does not establish application instrumentation or lossless logs.'}
    except Exception:
        snapshot['telemetry']={'status':'Telemetry checks unavailable'}
    try:
        reports = json.loads(subprocess.check_output(
            ['k3s','kubectl','-n','platform-system','get','configmap','home-host-security','-o','json'], timeout=15))['data']
        for host in snapshot.get('standaloneHosts',[]):
            if host.get('access'):reports[host['name']]=json.dumps({'access':host['access']})
        for node, raw in reports.items():
            access = json.loads(raw).get('access')
            if not access:
                coverage['host-access/'+node]={'ok':False,'error':'No access observation'}
                continue
            fresh = time.time()-dt.datetime.fromisoformat(access['observedAt']).timestamp()<300
            coverage['host-access/'+node]={'ok':fresh and not access.get('errors'),'observedAt':access['observedAt']}
            if fresh:
                values = {'key/'+k['account']+'/'+k['fingerprint']:k for k in access['authorizedKeys']}
                values.update({'config/'+c['path']:c for c in access['configurationDigests']})
                inventory(db,'host-access/'+node,values,stamp)
    except Exception as exc:
        coverage['host-access']={'ok':False,'error':type(exc).__name__}
    versions = {n['name']:{k:n.get(k) for k in ('kubernetes','kernel','runtime')} for n in snapshot.get('nodes',[])}
    versions.update({w['namespace']+'/'+w['name']:w.get('images') for w in snapshot.get('workloads',[]) if w.get('kind')!='Job'})
    inventory(db,'versions',versions,stamp)
    snapshot['reviewCoverage']=coverage
    snapshot['serviceErrors']=service_errors.observe(snapshot,stamp)
    db.execute('INSERT INTO samples VALUES (?,?)',(stamp,json.dumps(snapshot)))
    cutoff=(dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=30)).isoformat()
    for table,field in [('samples','at'),('changes','at'),('events','lastAt'),('audits','at'),('packets','at'),('reviews','at')]:
        db.execute(f'DELETE FROM {table} WHERE {field} < ?', (cutoff,))
    db.commit()
    atomic(PUBLIC/'observability.json',observability.timeline(db,stamp),0o644)
    db.close()
    print('Projected operations observation retained; coverage recorded.')


def packet(config):
    db=connect()
    latest=db.execute('SELECT at,body FROM samples ORDER BY at DESC LIMIT 1').fetchone()
    if not latest or time.time()-dt.datetime.fromisoformat(latest[0]).timestamp()>180:
        raise ValueError('Fresh retained observation required')
    snapshot=json.loads(latest[1])
    cutoff=(dt.datetime.now(dt.timezone.utc)-dt.timedelta(hours=24)).isoformat()
    first=db.execute('SELECT MIN(at) FROM samples').fetchone()[0]
    history=db.execute('SELECT at,body FROM samples WHERE at>=? ORDER BY at',(cutoff,)).fetchall()
    rid='R-'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+secrets.token_hex(3)
    evidence=[]
    def add(eid,kind,body):
        evidence.append({'id':eid,'kind':kind,'observation':body})
    current={k:v for k,v in snapshot.items() if k not in ('pods','workloads','reviewCoverage','observability','review','briefing')}
    # Workflow notes are agent activity, not health evidence; retain algorithmic assessments.
    current['security']={k:v for k,v in current.get('security',{}).items() if k!='workItems'}
    services=dict(current.get('host',{}).get('services',{}))
    backup=services.pop('backup',{})
    current['host']={**current.get('host',{}),'services':services,
        'scheduledBackupJob':{'type':'oneshot','lastResult':backup.get('Result'),
            'lastExitAt':backup.get('ExecMainExitTimestamp'),'lastExitEpoch':backup.get('lastExitEpoch'),
            'inactiveBetweenRunsIsExpected':True,'notARestoreTest':True}}
    current['workloads']=[{**{k:w.get(k) for k in ('namespace','name','kind','healthy','ready','desired','images')},
                          'nodes':sorted({p.get('node','Pending') for p in w.get('pods',[])})}
                         for w in snapshot.get('workloads',[]) if w.get('kind')!='Job']
    jobs={}
    for w in snapshot.get('workloads',[]):
        if w.get('kind')=='Job':
            group=jobs.setdefault(w['namespace'],{'total':0,'healthy':0});group['total']+=1;group['healthy']+=bool(w.get('healthy'))
    current['jobTotalsByNamespace']=jobs
    sources=snapshot.get('sources',{})
    add('H-status','explicit backend current markers',{
        'observedAt':snapshot.get('generatedAt'),
        'nodes':{'ready':sum(bool(n.get('ready')) for n in snapshot.get('nodes',[])),'total':len(snapshot.get('nodes',[]))},
        'workloads':{'healthy':sum(bool(w.get('healthy')) for w in snapshot.get('workloads',[])),'total':len(snapshot.get('workloads',[]))},
        'webServices':{s['name']:s.get('probe',{}).get('state','unknown') for s in snapshot.get('services',[])},
        'standaloneDns':{h['name']:{'available':h.get('available'),'service':h.get('service'),'checks':h.get('dns')} for h in snapshot.get('standaloneHosts',[])},
        'failedSources':[k for k,v in sources.items() if not v.get('ok')],
        'versionAndSecurityAssessmentCounts':snapshot.get('security',{}).get('counts'),
        'telemetry':snapshot.get('telemetry'),
        'operationsBackup':snapshot.get('operationsBackup'),
        'applicationServiceErrors':snapshot.get('serviceErrors'),
        'backupSemantics':'An inactive oneshot service between scheduled runs is expected, not a backup failure. Scratch restore is verification of backup copies, not a repair of running workloads.',
        'accessSemantics':'Report observed changes only. Authorization and complete revocation are not assessed.',
        'causality':'No verifiedCause is established for earlier restarts/probe failures. Do not infer one.'})
    add('H-current','current cluster snapshot',current)
    add('H-history','health history',health_history(history))
    changes={}
    for eid,changed_at,body in db.execute('SELECT id,at,body FROM changes WHERE at>=? ORDER BY at',(cutoff,)):
        item=json.loads(body);key=(item.get('source'),item.get('resource'))
        group=changes.setdefault(key,{'source':key[0],'resource':key[1],'count':0,'firstAt':changed_at,
            'lastAt':changed_at,'before':item.get('before'),'after':None,'actor':item.get('actor'),'sampleChangeIds':[]})
        group['count']+=1;group['lastAt']=changed_at;group['after']=item.get('after')
        if len(group['sampleChangeIds'])<3:group['sampleChangeIds'].append(eid)
    for key,group in changes.items():add('C-group-'+hashlib.sha256(repr(key).encode()).hexdigest()[:12],'change aggregate',group)
    audit_groups={}
    for eid,stamp,body in db.execute('SELECT id,at,body FROM audits WHERE at>=? ORDER BY at',(cutoff,)):
        a=json.loads(body)
        key=tuple(a.get(k) for k in ('actor','verb','resource','subresource','namespace','statusCode'))
        g=audit_groups.setdefault(key,{'actor':a.get('actor'),'verb':a.get('verb'),'resource':a.get('resource'),
            'namespace':a.get('namespace'),'subresource':a.get('subresource'),'statusCode':a.get('statusCode'),
            'count':0,'firstAt':stamp,'lastAt':stamp,'sampleNames':[],'sampleAuditIds':[],
            'source':'Metadata-only Kubernetes audit; repeated identical actor/operation/namespace/outcome grouped; full records retained.'})
        g['count']+=1;g['lastAt']=stamp
        if a.get('name') not in g['sampleNames'] and len(g['sampleNames'])<5:g['sampleNames'].append(a.get('name'))
        if len(g['sampleAuditIds'])<5:g['sampleAuditIds'].append(eid)
    for key,g in audit_groups.items():add('A-group-'+hashlib.sha256(repr(key).encode()).hexdigest()[:12],'access audit aggregate',g)
    # Aggregate by reason/resource; preserve counts, time span and representative messages.
    groups={}
    for eid,first_at,last_at,count,body in db.execute('SELECT * FROM events WHERE lastAt>=? ORDER BY lastAt',(cutoff,)):
        e=json.loads(body)
        parts=e['resource'].split('/',2)
        key=(e['type'],e['reason'],parts[0],parts[1] if len(parts)>1 else '',e.get('source') or '')
        g=groups.setdefault(key,{'type':e['type'],'reason':e['reason'],'resourceKind':key[2],'namespace':key[3], 'source':key[4],
                                'occurrences':0,'firstAt':first_at,'lastAt':last_at,'samples':[],'sampleEventIds':[],'targets':set(),'eventCount':0})
        g['occurrences']+=count;g['firstAt']=min(g['firstAt'],first_at);g['lastAt']=max(g['lastAt'],last_at)
        if e['message'] not in g['samples']:
            if len(g['samples'])==3:g['samples'].pop(1)
            g['samples'].append(e['message'])
        g['eventCount']+=1;g['targets'].add(e['resource'])
        if len(g['sampleEventIds'])<5:g['sampleEventIds'].append(eid)
    for key,g in sorted(groups.items(),key=lambda x:(x[0][0]!='Warning',-x[1]['occurrences'])):
        g['distinctTargets']=len(g['targets']);g['sampleTargets']=sorted(g.pop('targets'))[:5]
        g['aggregation']='All retained matching events counted; up to 3 messages, 5 target names and 5 source IDs sampled. Full events retained in history.'
        if g['type']=='Normal' and g['reason'] in ('Started','Created','Pulled','Pulling','Scheduled','SuccessfulCreate','SuccessfulDelete','ScalingReplicaSet','Killing'):
            g['samples']=[];g['sampleTargets']=g['sampleTargets'][:2];g['sampleEventIds']=g['sampleEventIds'][:2]
            g['aggregation']='Routine lifecycle events counted without message samples; full events retained in history.'
        else:
            g['sampleMessagesClipped']=any(len(m)>500 for m in g['samples'])
            g['samples']=[m[:500] for m in g['samples'][:2]]
        add('G-'+hashlib.sha256(repr(key).encode()).hexdigest()[:12],'event group',g)
    # Version-controlled maintenance receipts are evidence of checks, not authorization.
    receipts=Path('/var/lib/nail-soup-maintenance')
    if receipts.exists():
        for file in sorted(receipts.glob('*.json')):
            if file.stat().st_mtime>=dt.datetime.fromisoformat(cutoff).timestamp():
                try:
                    obj=json.loads(file.read_text())
                    # Explicit projection; never publish arbitrary receipt fields.
                    add('M-'+hashlib.sha256(file.name.encode()).hexdigest()[:12],'maintenance receipt',
                        {k:obj[k] for k in ('completedAt','version','nodes','checks','verification','snapshot','restoreVerified') if k in obj})
                except (OSError,ValueError):pass
    stamp=now()
    result={'id':rid,'generatedAt':stamp,'windowStart':cutoff,'windowEnd':latest[0], 'historyStartsAt':first,
            'coverage':{k:{'collectionSucceeded':v.get('ok'),**{f:x for f,x in v.items() if f!='ok'}} for k,v in snapshot['reviewCoverage'].items()}, 'evidence':evidence,
            'limitations':['History begins at collector enrollment; baseline identities are not additions.',
              'Events are best-effort; retained event counts may include occurrences before this window.',
              'Secret resourceVersion changes do not prove credential-value rotation. No Secret values are read.',
              'Access changes without an audit actor are snapshot differences; no authorization conclusion follows.',
              'Control-plane, ingress and storage availability require independent failure-domain and restore verification.',
              'Raw application logs and application dependency security are outside this review packet.']}
    # Keep a rolling baseline comparison as aggregates, not seven days of repeated snapshots.
    week=(dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=7)).isoformat()
    week_rows=db.execute('SELECT at,body FROM samples WHERE at>=? ORDER BY at',(week,)).fetchall()
    add('H-week','seven-day comparison',health_history(week_rows))
    text=render_report(result)
    result.update(text=text,characters=len(text),estimatedTokens=(len(text)+1)//2,tokenEstimateMethod='characters / 2; conservative estimate, not model tokenizer')
    db.execute('INSERT INTO packets VALUES (?,?,?)',(rid,stamp,json.dumps(result)))
    db.commit();db.close()
    atomic(ROOT/'packet.json',result)
    atomic(PUBLIC/'review-packet.json',result,0o644)
    print('Operations packet published: '+rid+'; '+str(len(text))+' characters.')
    return result


def relative_times(value, anchor):
    """Keep exact timestamps in JSON evidence; render ages for the prose model."""
    if isinstance(value,dict):return {k:relative_times(v,anchor) for k,v in value.items()}
    if isinstance(value,list):return [relative_times(v,anchor) for v in value]
    if isinstance(value,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|\+00:00)',value):
        delta=dt.datetime.fromisoformat(anchor).timestamp()-dt.datetime.fromisoformat(value.replace('Z','+00:00')).timestamp()
        return '[seconds:'+str(max(0,round(delta)))+'] before report generation'
    return value


def render_report(packet):
    """Minified JSON preserves types and exact IDs with the pinned model tokenizer."""
    data=relative_times({k:v for k,v in packet.items() if k not in ('text','characters','estimatedTokens','tokenEstimateMethod')},packet['generatedAt'])
    body=json.dumps(data,ensure_ascii=False,separators=(',',':'))
    return PROMPT.read_text().strip()+'\n\nBEGIN OBSERVATIONS\n'+body+'\nEND OBSERVATIONS\n'

REVIEW_REQUEST='Write one or two short paragraphs, under 180 words. Begin with "The current markers show" and describe H-status readiness/probe results and current service-error observations. Then explain the most material observed changes or follow-up. Cite only exact supplied evidence IDs separately, such as [H-status] [H-history]. Use [seconds:N] for durations and [seconds:N] ago for ages, copying N exactly from evidence. Omit clock times. Report available releases separately from confirmed findings. Do not infer causes, urgency or security impact from version counts or claim full coverage. An inactive oneshot backup is expected between runs. Scratch restore verifies backup copies, not live remediation. For access, report only consequential writes as actor/operation/target/outcome. Omit routine token issuance, any absence-of-misuse statement and all general access-safety conclusions. Prefer concrete service errors and observed recovery to an access assessment.'


def review_messages(packet):
    # Put the exact finite citation vocabulary next to the generation request,
    # rather than making the small model recover it from a long JSON document.
    request=REVIEW_REQUEST+'\nAllowed citation IDs (copy exactly; never cite field names): '+', '.join(e['id'] for e in packet['evidence'])
    return [{'role':'system','content':PROMPT.read_text()},
            {'role':'user','content':packet['text'].split('\nBEGIN OBSERVATIONS\n',1)[1]},
            {'role':'user','content':request}]


def count_tokens(config,messages,key):
    result=fetch(config['gateway']+'/utils/token_counter',config,{'model':config.get('model','operations-review'),'messages':messages},key)
    if result.get('tokenizer_type')!='huggingface_tokenizer' or not isinstance(result.get('total_tokens'),int):
        raise ValueError('Model-specific tokenizer unavailable')
    return result['total_tokens']


def fit_review_input(packet,config,key,counter=count_tokens):
    context=config.get('reviewContextTokens',65536);output=650;margin=2048;limit=context-output-margin
    result=dict(packet);messages=review_messages(result);tokens=counter(config,messages,key)
    budget={'contextTokens':context,'reservedOutputTokens':output,'safetyMarginTokens':margin,
            'fullInputTokens':tokens,'inputTokens':tokens,'aggregationFallback':False,'format':'minified JSON'}
    if tokens>limit:
        mandatory=[e for e in packet['evidence'] if e['id'] in ('H-status','H-current','H-history','H-week')]
        rest=[e for e in packet['evidence'] if e not in mandatory]
        rest.sort(key=lambda e:(0 if e['kind']=='change aggregate' else 1 if e['kind']=='maintenance receipt' else
                               2 if e.get('observation',{}).get('type')=='Warning' else 3))
        for size in (40,20,10,0):
            result={k:v for k,v in packet.items() if k not in ('text','characters','estimatedTokens','tokenEstimateMethod')}
            result['evidence']=mandatory+rest[:size]
            result['modelSelection']={'totalEvidenceRecords':len(packet['evidence']),'includedEvidenceRecords':len(result['evidence']),
                'reason':'Model context budget exceeded. Current markers/component inventory/history remain mandatory; changes, maintenance and warnings prioritized; complete aggregates remain in the full report.'}
            result['text']=render_report(result);messages=review_messages(result);tokens=counter(config,messages,key)
            if tokens<=limit:break
        if tokens>limit:raise ValueError('Required evidence exceeds model context budget')
        budget.update(inputTokens=tokens,aggregationFallback=True)
    result.update(characters=len(result['text']),estimatedTokens=tokens,tokenEstimateMethod='Pinned model tokenizer via LiteLLM; chat-format differences covered by safety margin')
    return result,messages,budget


def health_history(rows):
    transitions={}; previous={}; restarts={}; max_gap=0;last=None
    error_groups={};error_samples=0;complete_error_samples=0
    for stamp,body in rows:
        s=json.loads(body)
        errors=s.get('serviceErrors',{})
        if errors:
            error_samples+=1
            complete_error_samples+=all(errors.get('coverage',{}).get(k) for k in ('logs','scheduledServices','pods'))
            observed={**{k:{'logErrors':v} for k,v in errors.get('logErrorsByService',{}).items()}}
            for name,count in errors.get('podErrorsByService',{}).items():observed.setdefault(name,{})['failedPods']=count
            for unit in errors.get('failedServices',[]):observed.setdefault('control/'+unit['unit'],{})['failedUnits']=1
            for name,counts in observed.items():
                g=error_groups.setdefault(name,{'service':name,'samplesWithErrors':0,'sampledLogErrors':0,'maxFailedPods':0,'maxFailedUnits':0,'firstAt':stamp,'lastAt':stamp})
                g['samplesWithErrors']+=1;g['lastAt']=stamp;g['sampledLogErrors']+=counts.get('logErrors',0)
                g['maxFailedPods']=max(g['maxFailedPods'],counts.get('failedPods',0));g['maxFailedUnits']=max(g['maxFailedUnits'],counts.get('failedUnits',0))
        t=dt.datetime.fromisoformat(stamp).timestamp()
        if last:max_gap=max(max_gap,t-last)
        last=t
        states={**{'node/'+n['name']:n['ready'] for n in s.get('nodes',[])},
                **{'workload/'+w['namespace']+'/'+w['name']:w['healthy'] for w in s.get('workloads',[]) if w.get('kind')!='Job'},
                **{'web/'+w['name']:w.get('probe',{}).get('state') for w in s.get('services',[])}}
        for key,value in states.items():
            if key in previous and previous[key]!=value:
                group=transitions.setdefault(key,{'resource':key,'count':0,'firstAt':stamp})
                group.update(at=stamp,before=previous[key],after=value,count=group['count']+1)
        previous=states
        owners={(p.get('namespace'),p.get('uid')):w['namespace']+'/'+w['name']
                for w in s.get('workloads',[]) if w.get('kind')!='Job' for p in w.get('pods',[])}
        for p in s.get('pods',[]):
            key=p.get('namespace','')+'/'+p['name']+'/'+str(p.get('uid') or 'uid-unavailable');r=p.get('restarts',0)
            entry=restarts.setdefault(key,{'first':r,'last':r,'max':r,'owner':owners.get((p.get('namespace'),p.get('uid')),p.get('namespace','')+'/unmapped-pods')})
            entry['last']=r;entry['max']=max(entry['max'],r)
    deltas={}
    for row in restarts.values():
        delta=row['max']-row['first']
        if delta:deltas[row['owner']]=deltas.get(row['owner'],0)+delta
    return {'sampleCount':len(rows),'maxCollectionGapSeconds':round(max_gap),
            'transitions':list(transitions.values()),'restartDeltas':deltas,'restartSeriesCount':len(restarts),
            'serviceErrors':{'observedSamples':error_samples,'completeSamples':complete_error_samples,'byService':list(error_groups.values()),
                'semantics':'Sampled one-minute log windows may overlap or have gaps; sampledLogErrors is not a deduplicated incident total. Failed-state peaks are not summed as new incidents. No cause inferred.'},
            'note':'Pod-name lifetime counters; recreated pods begin a new series. No delta before first observation.'}


def format_summary(text, packet):
    """Report mechanical issues without evaluating or withholding agent prose."""
    text=text.strip()
    issues=[]
    paragraphs=[p for p in re.split(r'\n\s*\n',text) if p.strip()]
    if not text:issues.append('The model returned no assessment text.')
    elif not 1<=len(paragraphs)<=2:issues.append('Expected one or two paragraphs.')
    if len(text.split())>240 or len(text)>4000:issues.append('Assessment exceeds the requested length.')
    if re.search(r'(?m)^\s*(?:#|[-*] )',text):issues.append('Assessment contains headings or list markup.')
    allowed={e['id'] for e in packet['evidence']}
    tags=re.findall(r'\[([^\[\]\n]+)\]',text)
    citations=set()
    for tag in tags:
        if tag in allowed:citations.add(tag)
        elif not re.fullmatch(r'seconds:(?:0|[1-9]\d{0,14})',tag):
            issues.append('Unresolved bracket tag: ['+tag+']')
    remainder=re.sub(r'\[[^\[\]\n]+\]','',text)
    if '[' in remainder or ']' in remainder:issues.append('Malformed bracket tag.')
    return text,sorted(citations),list(dict.fromkeys(issues))


def review(config):
    started_ns=time.time_ns()
    packet_data=json.loads((ROOT/'packet.json').read_text())
    if not packet_data.get('id') or time.time()-dt.datetime.fromisoformat(packet_data['generatedAt']).timestamp()>600:
        raise ValueError('Fresh report required')
    key=Path('/etc/nail-soup-review/gateway-key').read_text().strip()
    progress('tokenization')
    packet_data,messages,budget=fit_review_input(packet_data,config,key)
    started=time.monotonic()
    progress('inference')
    response=fetch(config['gateway']+'/v1/chat/completions',config,{
        'model':config.get('model','operations-review'),'messages':messages,
        'temperature':0.1,'max_tokens':650,'stream':False},key)
    atomic(ROOT/'last-candidate.json',{'reportId':packet_data['id'],'at':now(),'response':response})
    progress('validation')
    choice=response['choices'][0]
    text,citations,issues=format_summary(choice['message'].get('content') or '',packet_data)
    if choice.get('finish_reason')!='stop':issues.append('Model output may be incomplete.')
    result={'reviewSchema':4,'generatedAt':now(),'reportId':packet_data['id'],'reportGeneratedAt':packet_data['generatedAt'],
            'windowStart':packet_data['windowStart'],'windowEnd':packet_data['windowEnd'],
            'model':config.get('model','operations-review'),'responseModel':response.get('model'),'gateway':'LiteLLM','author':'agent','text':text,'evidenceIds':citations,'formatIssues':issues,'finishReason':choice.get('finish_reason'),
            'durationSeconds':round(time.monotonic()-started,2),'usage':response.get('usage',{}),
            'status':'available','schedule':'hourly; operator on demand','healthEvidence':False,'inputBudget':budget}
    result['traceId']=trace_review(started_ns,result)
    db=connect();db.execute('INSERT INTO reviews VALUES (?,?,?)',(packet_data['id'],result['generatedAt'],json.dumps(result)));db.commit();db.close()
    atomic(ROOT/'review.json',result)
    atomic(PUBLIC/'review-input.json',packet_data,0o644)
    atomic(PUBLIC/'review.json',result,0o644)
    atomic(PUBLIC/'review-status.json',{'lastAttemptAt':result['generatedAt'],'ok':True,'state':'available','stage':'published'},0o644)
    print('Overview review published for '+packet_data['id']+' through the configured inference route.')


def run():
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['collect','packet','review','cycle']);args=parser.parse_args()
    os.umask(0o077)
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (ROOT/'operation.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        try:
            if args.action in ('review','cycle'):progress('configuration')
            config=json.loads(CONFIG.read_text())
            if args.action in ('collect','cycle'):
                if args.action=='cycle':progress('collection')
                collect(config)
            if args.action in ('packet','cycle'):
                if args.action=='cycle':progress('report')
                packet(config)
            if args.action in ('review','cycle'):review(config)
        except Exception as exc:
            safe_errors={'Fresh retained observation required','Fresh report required','Report exceeds configured laptop context budget',
                'Metadata-only response required',
                'Model-specific tokenizer unavailable','Required evidence exceeds model context budget'}
            detail=str(exc) if isinstance(exc,ValueError) and str(exc) in safe_errors else type(exc).__name__
            if isinstance(exc,urllib.error.HTTPError):detail='HTTP '+str(exc.code)
            detail+=' during '+CURRENT_PHASE
            if args.action in ('review','cycle'):
                atomic(PUBLIC/'review-status.json',{'lastAttemptAt':now(),'ok':False,'state':'failed','stage':CURRENT_PHASE,'error':detail+'; previous summary retained'},0o644)
            print('Operations '+args.action+' failed: '+detail+'; access material withheld.')
            raise SystemExit(1)


if __name__=='__main__':run()
