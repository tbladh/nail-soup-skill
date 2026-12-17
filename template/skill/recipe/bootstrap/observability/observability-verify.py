"""Read private telemetry APIs and assert actual log/metric/trace arrival."""
import argparse
import re
import json
from pathlib import Path
import time
import sqlite3
import base64
import urllib.parse
import urllib.request

config=json.loads(Path('/etc/nail-soup-review/telemetry-relay.json').read_text())
services=config['services']


def get(name,port,path):
    headers={'Accept':'application/json'}
    if name=='grafana':
        credentials=json.loads(Path('/etc/nail-soup-observability/credentials.json').read_text())
        headers['Authorization']='Basic '+base64.b64encode(('operator:'+credentials['operator_password']).encode()).decode()
    request=urllib.request.Request('http://'+services[name]+':'+str(port)+path,headers=headers)
    with urllib.request.urlopen(request,timeout=15) as response:
        return json.load(response)


def verify(trace_id=None, expected_metrics=()):
    nodes=get('mimir',9009,'/prometheus/api/v1/query?'+urllib.parse.urlencode({'query':'count by(node) (node_uname_info)'}))
    present={r['metric']['node'] for r in nodes['data']['result']}
    expected = set(config.get('expectedNodes', []))
    assert expected, 'Configure expectedNodes from the selected inventory before verification'
    assert present==expected, 'Node metrics coverage incomplete'
    up=get('mimir',9009,'/prometheus/api/v1/query?'+urllib.parse.urlencode({'query':'up'}))
    targets = {(r['metric'].get('node'), r['metric'].get('job'), r['metric'].get('namespace')) for r in up['data']['result']}
    for node in expected:
        jobs = {job for host, job, _ in targets if host == node}
        assert {'alloy', 'integrations/unix'} <= jobs, 'Host scrape targets missing'
    assert {'grafana','loki','mimir','tempo'} <= {job for _,job,_ in targets}, 'Platform scrape targets missing'
    for item in expected_metrics:
        assert any(job == item['service'] and ns == item['namespace'] for _,job,ns in targets), 'Application scrape target missing'
    assert all(float(r['value'][1])==1 for r in up['data']['result']), 'One or more scrape targets unavailable'
    labels=get('loki',3100,'/loki/api/v1/label/node/values')['data']
    assert present<=set(labels), 'Node log coverage incomplete'
    logs=get('loki',3100,'/loki/api/v1/query_range?'+urllib.parse.urlencode({'query':'{job="containers"}','limit':1,'since':'30m'}))
    assert logs['data']['result'], 'No container logs retained'
    journal=get('loki',3100,'/loki/api/v1/query_range?'+urllib.parse.urlencode({'query':'{job="systemd"}','limit':1,'since':'30m'}))
    assert journal['data']['result'], 'No system journal logs retained'
    synthetic = trace_id is not None
    if not synthetic:
        trace_id=json.loads(Path('/var/lib/nail-soup-observer/review.json').read_text()).get('traceId')
    assert trace_id and re.fullmatch('[a-fA-F0-9]{32}',trace_id), 'Supply a valid trace ID'
    trace=get('tempo',3200,'/api/traces/'+trace_id)
    assert trace.get('batches') or trace.get('resourceSpans'), 'Trace missing'
    prior_trace=None
    if not synthetic:
        backup=json.loads(Path('/var/lib/nail-soup-observer/operations-backup.json').read_text())
        with sqlite3.connect('file:/var/lib/nail-soup-review/history.sqlite3?mode=ro',uri=True) as db:
            prior=db.execute('SELECT body FROM reviews WHERE at < ? ORDER BY at DESC LIMIT 1',(backup['completedAt'],)).fetchone()
        if prior:
            prior_trace=json.loads(prior[0]).get('traceId')
            if prior_trace:
                restored_trace=get('tempo',3200,'/api/traces/'+prior_trace)
                assert restored_trace.get('batches') or restored_trace.get('resourceSpans'), 'Pre-backup trace did not survive Tempo restart'
    grafana=get('grafana',3000,'/api/health')
    assert grafana['database']=='ok'
    datasources=get('grafana',3000,'/api/datasources')
    assert {d['uid'] for d in datasources}=={'loki','mimir','tempo'}
    dashboard=get('grafana',3000,'/api/dashboards/uid/nail-soup')
    assert len(dashboard['dashboard']['panels'])==4
    result={'verifiedAt':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'nodeMetrics':sorted(present),
            'scrapeTargets':len(up['data']['result']),'allScrapesUp':True,'nodeLogs':sorted(set(labels)),
            'containerLogs':True,'journals':True,'reviewTrace':None if synthetic else trace_id,'syntheticTrace':trace_id if synthetic else None,'priorReviewTraceSurvivedRestart':prior_trace,
            'grafanaDatasources':['loki','mimir','tempo'],'provisionedDashboardPanels':4}
    receipt='telemetry-synthetic.json' if synthetic else 'telemetry-acceptance.json'
    (Path('/var/lib/nail-soup-review')/receipt).write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--synthetic-trace',help='Check the supplied trace instead of reviewer and backup history')
    parser.add_argument('--expected-metrics',type=json.loads,default=[])
    args=parser.parse_args()
    verify(args.synthetic_trace, args.expected_metrics)
