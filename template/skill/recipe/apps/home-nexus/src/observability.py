"""Allowlisted, sampled health history. No logs, credentials or model conclusions."""
import datetime as dt
import json

GROUPS=('nodes','workloads','web','dns','errors')


def epoch(value):
    try:return dt.datetime.fromisoformat(value.replace('Z','+00:00')).timestamp()
    except (ValueError,TypeError,AttributeError):return None


def markers(snapshot, at):
    if epoch(snapshot.get('generatedAt')) is None or abs(at-epoch(snapshot['generatedAt']))>90:
        return dict.fromkeys(GROUPS,'unknown')
    sources=snapshot.get('sources',{})
    def available(*names):return all(sources.get(n,{}).get('ok') for n in names)
    nodes=snapshot.get('nodes',[]);work=[w for w in snapshot.get('workloads',[]) if w.get('kind')!='Job'];web=snapshot.get('services',[])
    result={
        'nodes':'unknown' if not nodes or not available('nodes') else 'bad' if any(not n.get('ready') for n in nodes) else 'warn' if any(n.get('pressures') for n in nodes) else 'up',
        'workloads':'unknown' if not work or not available('deployments','statefulsets','daemonsets','pods') else 'warn' if any(not w.get('healthy') for w in work) else 'up',
        'web':'unknown' if not web or not available('ingresses','endpoints') else 'bad' if any(s.get('probe',{}).get('state')=='down' for s in web) else 'unknown' if any(s.get('probe',{}).get('state') not in ('up','protected') for s in web) else 'up',
    }
    host=snapshot.get('host',{});secondary=snapshot.get('standaloneHosts',[])
    fresh=lambda h: epoch(h.get('observedAt')) is not None and abs(at-epoch(h['observedAt']))<=90
    result['dns']='unknown' if not fresh(host) or not secondary or any(not h.get('available') or not fresh(h) for h in secondary) else 'bad' if not all(host.get('dns',{}).get(k) for k in ('udp','tcp','upstream')) or any(h.get('service')!='active' or not all(h.get('dns',{}).get(k) for k in ('udp','tcp','publicLookup')) for h in secondary) else 'up'
    errors=snapshot.get('serviceErrors',{})
    result['errors']=errors.get('attentionState','unknown') if fresh(errors) and errors.get('policyVersion')==2 else 'unknown'
    return result


def timeline(db, stamp):
    end=epoch(stamp);step=300;start=(int(end)//step-287)*step
    rows=[{'at':dt.datetime.fromtimestamp(start+i*step,dt.timezone.utc).isoformat(),'samples':0,**dict.fromkeys(GROUPS,'unknown')} for i in range(288)]
    states=[{g:[] for g in GROUPS} for _ in rows]
    current_errors={}
    for at,body in db.execute('SELECT at,body FROM samples WHERE at>=? ORDER BY at',(rows[0]['at'],)):
        t=epoch(at)
        if t is None or t>end:continue
        index=int((t-start)//step)
        if not 0<=index<len(rows):continue
        rows[index]['samples']+=1
        error=json.loads(body).get('serviceErrors',{})
        current_errors=error
        if error.get('policyVersion')!=2:rows[index]['legacyErrorSamples']=rows[index].get('legacyErrorSamples',0)+1
        for key,source in [('unexpectedLogCount','unexpectedLogCount'),('routineLogCount','routineLogCount'),('criticalLogCount','criticalLogCount')]:
            rows[index][key]=max(rows[index].get(key,0),error.get(source,0))
        rows[index]['errorCount']=max(rows[index].get('errorCount',0),json.loads(body).get('serviceErrors',{}).get('observedErrorCount',0))
        for g,state in markers(json.loads(body),t).items():states[index][g].append(state)
    for i,row in enumerate(rows):
        # Worst observed condition wins. Sparse full buckets remain unknown.
        sparse=row['samples']<3 and i<len(rows)-1
        for g,values in states[i].items():
            row[g]='bad' if 'bad' in values else 'warn' if 'warn' in values else 'unknown' if sparse or not values or 'unknown' in values else 'up'
    return {'generatedAt':stamp,'windowStart':rows[0]['at'],'windowEnd':stamp,'bucketSeconds':step,'points':rows,
            'currentServiceErrors':current_errors,
            'origin':'algorithmic','scope':'Sampled readiness, workload, web, DNS and classified service-error checks; not continuous uptime or an SLO. Worst observed state per five-minute bucket; missing/sparse data is unknown.'}
