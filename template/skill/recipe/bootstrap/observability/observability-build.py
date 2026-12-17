"""Build pinned, internal-only LGTM resources. No runtime secrets in output."""
import hashlib
import ipaddress
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grafana_sso
from grafana_sso import origin as https_origin

ROOT=Path(__file__).resolve().parents[2]
PINS=json.loads((ROOT/'config/observability.json').read_text())
NS='home-observability'


def build(node, component=None, allowed_addresses=(), grafana_origin=None, frame_origins=None,
          grafana_sso_policy=None, grafana_sso_ca=None, grafana_sso_secret_version=None):
    if grafana_sso_policy is not None:
        grafana_sso_policy=grafana_sso.validate(grafana_sso_policy)
        if component not in (None,'grafana'):
            raise ValueError('SSO changes belong to the Grafana release, not sibling components')
        if grafana_origin is None: grafana_origin=grafana_sso_policy['origin']
        if frame_origins is None: frame_origins=grafana_sso_policy['frameOrigins']
    elif grafana_sso_ca is not None or grafana_sso_secret_version is not None:
        raise ValueError('SSO trust and credential references require an explicit policy')
    if component in (None,'grafana') and grafana_origin is None:
        raise ValueError('Supply the site Grafana HTTPS origin or its SSO policy')
    if grafana_origin is not None: grafana_origin=https_origin(grafana_origin)
    if frame_origins is None: frame_origins=[]
    if not isinstance(frame_origins,(tuple,list)):raise ValueError('Frame origins must be a list')
    frame_origins=[https_origin(value) for value in frame_origins]
    if grafana_sso_policy is not None:
        if grafana_origin!=grafana_sso_policy['origin'] or frame_origins!=grafana_sso_policy['frameOrigins']:
            raise ValueError('Grafana origin/CSP and the selected SSO policy must agree')
    if component is not None and component not in ('loki','mimir','tempo','grafana'):raise ValueError('Unknown observability component')
    addresses = sorted({str(ipaddress.IPv4Address(address)) for address in allowed_addresses})
    if not component and not addresses:
        raise ValueError('Explicit enrolled telemetry source addresses are required')
    docs=[]
    def obj(kind,name,spec=None,**extra):
        value={'apiVersion':'v1','kind':kind,'metadata':{'name':name,'namespace':NS},**extra}
        if spec is not None:value['spec']=spec
        docs.append(value);return value
    docs.append({'apiVersion':'v1','kind':'Namespace','metadata':{'name':NS}})
    configs={
      'loki':'''auth_enabled: false
server:
  http_listen_port: 3100
common:
  path_prefix: /data/loki
  replication_factor: 1
  ring:
    kvstore:
      store: inmemory
schema_config:
  configs:
    - from: 2026-01-01
      store: tsdb
      object_store: filesystem
      schema: v13
      index:
        prefix: index_
        period: 24h
storage_config:
  filesystem:
    directory: /data/loki/chunks
compactor:
  working_directory: /data/loki/compactor
  retention_enabled: true
  delete_request_store: filesystem
limits_config:
  retention_period: 336h
  ingestion_rate_mb: 2
  ingestion_burst_size_mb: 4
  max_query_lookback: 336h
  max_line_size: 256KB
  max_line_size_truncate: true
  max_line_size_truncate_identifier: " [truncated: exceeds 256KB]"
analytics:
  reporting_enabled: false
''',
      'mimir':'''multitenancy_enabled: false
server:
  http_listen_port: 9009
ingest_storage:
  enabled: false
blocks_storage:
  backend: filesystem
  filesystem:
    dir: /data/mimir/blocks
  tsdb:
    dir: /data/mimir/tsdb
  bucket_store:
    sync_dir: /data/mimir/sync
ingester:
  ring:
    replication_factor: 1
    kvstore:
      store: inmemory
    instance_addr: 127.0.0.1
compactor:
  data_dir: /data/mimir/compactor
  sharding_ring:
    kvstore:
      store: inmemory
store_gateway:
  sharding_ring:
    replication_factor: 1
    kvstore:
      store: inmemory
limits:
  compactor_blocks_retention_period: 14d
ruler_storage:
  backend: filesystem
  filesystem:
    dir: /data/mimir/rules
alertmanager_storage:
  backend: filesystem
  filesystem:
    dir: /data/mimir/alerts
usage_stats:
  enabled: false
''',
      'tempo':'''server:
  http_listen_port: 3200
live_store:
  shutdown_marker_dir: /data/tempo/shutdown-marker
  wal:
    path: /data/tempo/live-store
block_builder:
  wal:
    path: /data/tempo/block-builder
backend_scheduler:
  local_work_path: /data/tempo/work
  provider:
    compaction:
      compaction:
        block_retention: 336h
distributor:
  receivers:
    otlp:
      protocols:
        http:
          endpoint: 0.0.0.0:4318
storage:
  trace:
    backend: local
    local:
      path: /data/tempo/blocks
    wal:
      path: /data/tempo/wal
usage_report:
  reporting_enabled: false
''',
      'grafana':f'''[server]
http_port = 3000
root_url = {grafana_origin}/
[server.custom_response_headers]
Content-Security-Policy = frame-ancestors 'self'{''.join(' '+origin for origin in frame_origins)}
[analytics]
reporting_enabled = false
check_for_updates = false
check_for_plugin_updates = false
[security]
disable_initial_admin_creation = false
allow_embedding = true
cookie_secure = true
cookie_samesite = lax
[auth]
disable_login_form = false
[auth.anonymous]
enabled = false
org_role = Viewer
[users]
viewers_can_edit = false
allow_sign_up = false
[plugins]
preinstall_disabled = true
public_key_retrieval_disabled = true
[paths]
data = /data
provisioning = /etc/grafana/provisioning
''',
    }
    ports={'loki':3100,'mimir':9009,'tempo':3200,'grafana':3000}
    for name in configs:
        if component and component != name: continue
        obj('PersistentVolumeClaim',name,{'accessModes':['ReadWriteOnce'],'storageClassName':'local-path','resources':{'requests':{'storage':'16Gi' if name!='grafana' else '1Gi'}}})
        data={'config.yaml':configs[name]}
        if name=='grafana':
            data['datasources.yaml']='apiVersion: 1\ndatasources:\n'+''.join(
              f'  - name: {n}\n    uid: {n.lower()}\n    type: {t}\n    access: proxy\n    url: http://{n.lower()}:{p}{suffix}\n    editable: false\n'
              for n,t,p,suffix in [('Loki','loki',3100,''),('Mimir','prometheus',9009,'/prometheus'),('Tempo','tempo',3200,'')])
            data['dashboards.yaml']='apiVersion: 1\nproviders:\n  - name: nail-soup\n    allowUiUpdates: true\n    options:\n      path: /etc/grafana/dashboards\n'
            panels=[]
            for i,(title,expr,ds) in enumerate([
                ('Node available memory','node_memory_MemAvailable_bytes','mimir'),
                ('Node CPU idle rate','rate(node_cpu_seconds_total{mode="idle"}[5m])','mimir'),
                ('Telemetry scrape health','up','mimir'),
                ('Review service logs','{job="systemd",unit=~"nail-soup-review.*"}','loki')]):
                panels.append({'id':i+1,'title':title,'type':'logs' if ds=='loki' else 'timeseries','gridPos':{'x':(i%2)*12,'y':(i//2)*9,'w':12,'h':9},
                               'datasource':{'type':'loki' if ds=='loki' else 'prometheus','uid':ds},'targets':[{'refId':'A','expr':expr}]})
            data['overview.json']=json.dumps({'uid':'nail-soup','title':'Nail Soup','schemaVersion':39,'version':1,'refresh':'1m','time':{'from':'now-6h','to':'now'},'panels':panels})
        obj('ConfigMap',name,data=data)
        mounts=[{'name':'config','mountPath':'/etc/service','readOnly':True},{'name':'data','mountPath':'/data'}]
        volumes=[{'name':'config','configMap':{'name':name}},{'name':'data','persistentVolumeClaim':{'claimName':name}}]
        args=['-config.file=/etc/service/config.yaml'] if name!='grafana' else []
        if name=='grafana':
            args=['--config=/etc/service/config.yaml']
            mounts.extend([{'name':'config','mountPath':'/etc/grafana/provisioning/datasources','readOnly':True},
                           {'name':'config','mountPath':'/etc/grafana/provisioning/dashboards','readOnly':True},
                           {'name':'config','mountPath':'/etc/grafana/dashboards','readOnly':True}])
            # Individual directories must contain only the appropriate provisioner files.
            volumes[0]['configMap']['items']=[{'key':'config.yaml','path':'config.yaml'}]
            mounts=mounts[:2]
            for key,dest in [('datasources.yaml','/etc/grafana/provisioning/datasources'),('dashboards.yaml','/etc/grafana/provisioning/dashboards'),('overview.json','/etc/grafana/dashboards')]:
                volume='config-'+key.split('.')[0]
                volumes.append({'name':volume,'configMap':{'name':name,'items':[{'key':key,'path':key}]}})
                mounts.append({'name':volume,'mountPath':dest,'readOnly':True})
        port=ports[name]
        container={'name':name,'image':PINS[name]['image'],'args':args,'workingDir':'/data','ports':[{'containerPort':port}],
          'securityContext':{'runAsUser':10001,'runAsGroup':10001,'runAsNonRoot':True,'allowPrivilegeEscalation':False,'readOnlyRootFilesystem':True,'capabilities':{'drop':['ALL']},'seccompProfile':{'type':'RuntimeDefault'},
                             'appArmorProfile':{'type':'Localhost','localhostProfile':'home-observability-container'}},
          'resources':{'requests':{'cpu':'50m','memory':'256Mi'},'limits':{'cpu':'1000m','memory':'1536Mi' if name=='mimir' else '768Mi'}},
          'volumeMounts':mounts,'readinessProbe':{'httpGet':{'path':'/api/health' if name=='grafana' else '/ready','port':port},'initialDelaySeconds':10,'periodSeconds':10},
          'startupProbe':{'httpGet':{'path':'/api/health' if name=='grafana' else '/ready','port':port},'failureThreshold':60,'periodSeconds':5}}
        if name=='tempo':container['ports'].append({'containerPort':4318})
        volumes.append({'name':'tmp','emptyDir':{'sizeLimit':'128Mi'}})
        mounts.append({'name':'tmp','mountPath':'/tmp'})
        if name=='grafana':
            container['envFrom']=[{'secretRef':{'name':'grafana-access'}}]
            container['env']=[{'name':'GF_PATHS_DATA','value':'/data'},{'name':'GF_PATHS_LOGS','value':'/data/logs'},
                              {'name':'GF_PATHS_PLUGINS','value':'/data/plugins'},{'name':'GF_PATHS_PROVISIONING','value':'/etc/grafana/provisioning'}]
        deploy=obj('Deployment',name,{'replicas':1,'strategy':{'type':'Recreate'},'selector':{'matchLabels':{'app':name}},'template':{
            'metadata':{'labels':{'app':name},'annotations':{'checksum/config':hashlib.sha256(json.dumps(data).encode()).hexdigest()}},
            'spec':{'nodeSelector':{'kubernetes.io/hostname':node},'automountServiceAccountToken':False,'securityContext':{'fsGroup':10001},
                    'terminationGracePeriodSeconds':120,'containers':[container],'volumes':volumes}}})
        deploy['apiVersion']='apps/v1'
        obj('Service',name,{'selector':{'app':name},'ports':[{'name':'http','port':port,'targetPort':port}]+([{'name':'otlp','port':4318,'targetPort':4318}] if name=='tempo' else [])})
    # Grafana's native sign-in fronts telemetry queries; only the UI port admits Traefik.
    policy=obj('NetworkPolicy','internal-observability',{'podSelector':{},'policyTypes':['Ingress','Egress'],
        'ingress':[{'from':[{'podSelector':{}}]},
                   {'from':[{'namespaceSelector':{'matchLabels':{'kubernetes.io/metadata.name':'kube-system'}},'podSelector':{'matchLabels':{'app.kubernetes.io/name':'traefik'}}}], 'ports':[{'protocol':'TCP','port':3000}]},
                   {'from':[{'namespaceSelector':{'matchLabels':{'nail-soup/telemetry':'enabled'}}}], 'ports':[{'protocol':'TCP','port':4318}]},
                   {'from':[{'ipBlock':{'cidr':address+'/32'}} for address in addresses],
                    'ports':[{'protocol':'TCP','port':3100},{'protocol':'TCP','port':9009},{'protocol':'TCP','port':4318}]}],
        'egress':[{'to':[{'podSelector':{}}]},{'to':[{'namespaceSelector':{'matchLabels':{'kubernetes.io/metadata.name':'kube-system'}}}],
                                           'ports':[{'protocol':'UDP','port':53},{'protocol':'TCP','port':53}]}]})
    policy['apiVersion']='networking.k8s.io/v1'
    if grafana_sso_policy is not None:
        grafana_sso.apply(docs,grafana_sso_policy,grafana_sso_ca,grafana_sso_secret_version)
    selected=[d for d in docs if d['kind'] in ('ConfigMap','Deployment','Service') and d['metadata']['name']==component]
    if component=='grafana' and grafana_sso_policy is not None:
        selected.extend(d for d in docs if (d['kind'],d['metadata']['name']) in
                        [('ConfigMap','grafana-oidc-ca'),('NetworkPolicy','grafana-identity-egress')])
    return {'apiVersion':'v1','kind':'List','items':selected if component else docs}


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('node');parser.add_argument('--component',choices=['loki','mimir','tempo','grafana'])
    parser.add_argument('--allowed-addresses', type=json.loads, default=[])
    parser.add_argument('--grafana-origin')
    parser.add_argument('--frame-origins',type=json.loads)
    parser.add_argument('--grafana-sso-policy',type=Path)
    parser.add_argument('--grafana-sso-ca',type=Path)
    parser.add_argument('--grafana-sso-secret-version')
    args=parser.parse_args()
    policy=json.loads(args.grafana_sso_policy.read_text()) if args.grafana_sso_policy else None
    if args.grafana_sso_policy and policy is None: parser.error('Expected a Grafana SSO policy')
    print(json.dumps(build(args.node,args.component,args.allowed_addresses,args.grafana_origin,args.frame_origins,policy,
                          args.grafana_sso_ca.read_text() if args.grafana_sso_ca else None,args.grafana_sso_secret_version)))
