"""Bounded error aggregates from classified logs and backend service/pod states.

No raw log messages, agent interpretation or inferred causes enter the result.
"""
import json
from pathlib import Path
import re
import subprocess
import urllib.parse
import urllib.request

ERROR_PATTERN=r'(?i)("(?:level|loglevel|severity|severity_text)"\s*:\s*"(?:error|fatal|critical)"|level=(?:error|fatal|critical)\b|^ERROR:)'
JOURNAL_ERRORS='err|crit|alert|emerg|error|critical|fatal'
CRITICAL_PATTERN=r'(?i)("(?:level|loglevel|severity|severity_text)"\s*:\s*"(?:fatal|critical)"|level=(?:fatal|critical)\b)'
CRITICAL_JOURNAL='crit|alert|emerg|critical|fatal'
# Tempo upstream #7403: only the scheduler's exact empty-queue response is routine.
TEMPO_IDLE_PATTERN=r'(caller=backendworker\.go:[0-9]+.*msg="error calling scheduler"|method=/tempopb.BackendScheduler/Next.*msg=gRPC).*err="rpc error: code = NotFound desc = no jobs found"'
TEMPO_STREAM=r'.*/pods/home-observability_tempo-[^/]+/tempo/.*'



def log_queries(pattern=ERROR_PATTERN, journal_levels=JOURNAL_ERRORS):
    # Priority-labelled entries and text-classified entries are disjoint, avoiding double counts.
    return ['sum by(filename) (count_over_time({job="containers"} |~ '+json.dumps(pattern)+' [1m]))',
            'sum by(node,unit) (count_over_time({job="systemd",level=~"'+journal_levels+'"} [1m]))',
            'sum by(node,unit) (count_over_time({job="systemd",level!~"'+journal_levels+'"} |~ '+json.dumps(pattern)+' [1m]))']


def aggregate(snapshot,stamp,series,units,coverage):
    owners={(p.get('namespace'),p.get('name')):w['namespace']+'/'+('jobs' if w.get('kind')=='Job' else w['name'])
            for w in snapshot.get('workloads',[]) for p in w.get('pods',[])}
    buckets={name:{} for name in ('raw','routine','critical')}
    for row in series:
        labels=row.get('metric',{});filename=labels.get('filename','')
        match=re.search(r'/pods/([^_]+)_([^_]+)_[^/]+/([^/]+)/',filename)
        if match:
            namespace,pod,container=match.groups()
            service=owners.get((namespace,pod),namespace+'/container/'+container)
        elif labels.get('node'):service=labels['node']+'/'+labels.get('unit','system-journal')
        else:service='unmapped-container-stream'
        groups=buckets[row.get('_classification','raw')]
        groups[service]=groups.get(service,0)+int(float(row['value'][1]))
    failed=[{'unit':u['unit'],'state':u['active']} for u in units if u.get('active')=='failed']
    bad_pods=[p for p in snapshot.get('pods',[]) if p.get('phase') in ('Failed','Unknown') or
              any(c.get('waitingReason') in ('CrashLoopBackOff','ImagePullBackOff','ErrImagePull','CreateContainerConfigError')
                  for c in p.get('containerStates',[]))]
    conditions={}
    for p in bad_pods:
        owner=owners.get((p.get('namespace'),p.get('name')),p.get('namespace','')+'/unmapped-pods')
        conditions[owner]=conditions.get(owner,0)+1
    groups=buckets['raw'];routine=buckets['routine'];critical=buckets['critical']
    unexpected={name:max(0,count-routine.get(name,0)) for name,count in groups.items()}
    unexpected={name:count for name,count in unexpected.items() if count}
    complete=all(coverage.get(k) for k in ('logs','scheduledServices','pods'))
    state='bad' if failed or bad_pods or sum(critical.values()) else 'warn' if unexpected else 'up' if complete else 'unknown'
    return {'policyVersion':2,'attentionState':state,
            'unexpectedLogCount':sum(unexpected.values()),'unexpectedLogsByService':unexpected,
            'routineLogCount':sum(routine.values()),'routineLogsByService':routine,
            'criticalLogCount':sum(critical.values()),'criticalLogsByService':critical,
            'routineRules':[{'id':'tempo-empty-scheduler','source':'https://github.com/grafana/tempo/issues/7403','description':'Exact Tempo scheduler NotFound / no jobs found signature; raw logs retained.'}],
            'observedAt':stamp,'windowSeconds':60,'logErrorCount':sum(groups.values()),'logErrorsByService':groups,
            'failedServices':failed,'podErrorsByService':conditions,
            'observedErrorCount':sum(groups.values())+len(failed)+len(bad_pods),'coverage':coverage,
            'policy':'Red: failed services/pods or fatal/critical logs. Amber: other non-routine error logs. Known Tempo empty-queue messages remain counted separately. Missing coverage cannot pass.',
            'scope':'Classified container and host-journal errors over one minute, currently failed nail-soup/home-access units on the control node and failed/unknown/crash-loop pod states. Journal severity labels or explicit error/fatal/critical text; not all formats are classified. No raw messages or causes inferred.'}


def observe(snapshot,stamp):
    series=[];units=[];coverage={'logs':False,'scheduledServices':False,'pods':snapshot.get('sources',{}).get('pods',{}).get('ok',False)}
    try:
        endpoint=json.loads(Path('/etc/nail-soup-review/telemetry-relay.json').read_text())['services']['loki']
        routine_query='sum by(filename) (count_over_time({job="containers",filename=~'+json.dumps(TEMPO_STREAM)+'} |~ '+json.dumps(ERROR_PATTERN)+' |~ '+json.dumps(TEMPO_IDLE_PATTERN)+' [1m]))'
        queries=[(q,'raw') for q in log_queries()]+[(q,'critical') for q in log_queries(CRITICAL_PATTERN,CRITICAL_JOURNAL)]+[(routine_query,'routine')]
        for query,classification in queries:
            url='http://'+endpoint+':3100/loki/api/v1/query?'+urllib.parse.urlencode({'query':query,'time':stamp})
            with urllib.request.urlopen(url,timeout=10) as response:data=json.load(response)
            if data.get('status')!='success':raise ValueError('Log aggregate unavailable')
            series.extend({**row,'_classification':classification} for row in data['data']['result'])
        coverage['logs']=True
    except Exception:pass
    try:
        rows=json.loads(subprocess.check_output(['systemctl','list-units','--all','--type=service','--output=json','--no-pager'],timeout=10))
        units=[u for u in rows if u['unit'].startswith(('nail-soup-','home-access-'))]
        coverage['scheduledServices']=True
    except Exception:pass
    return aggregate(snapshot,stamp,series,units,coverage)
