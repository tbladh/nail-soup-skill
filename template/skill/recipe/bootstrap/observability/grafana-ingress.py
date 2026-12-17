"""Render restricted Grafana HTTPS access; no credentials, mutation or public collectors."""
import argparse
import importlib.util
import ipaddress
import json
from pathlib import Path
from urllib.parse import urlsplit

spec=importlib.util.spec_from_file_location('observability_build',Path(__file__).with_name('observability-build.py'))
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


def build(origin,operator_networks):
    origin=module.https_origin(origin)
    parsed=urlsplit(origin)
    if parsed.port not in (None,443):raise ValueError('This ingress publishes standard HTTPS port 443')
    networks=[ipaddress.ip_network(value,strict=True) for value in operator_networks]
    if not networks or any(net.prefixlen<(24 if net.version==4 else 64) or net.is_multicast or net.is_unspecified for net in networks):
        raise ValueError('Explicit restricted operator networks are required')
    return {'apiVersion':'v1','kind':'List','items':[
        {'apiVersion':'traefik.io/v1alpha1','kind':'Middleware',
         'metadata':{'name':'grafana-operator-only','namespace':'home-observability'},
         'spec':{'ipAllowList':{'sourceRange':sorted({str(net) for net in networks})}}},
        {'apiVersion':'networking.k8s.io/v1','kind':'Ingress',
         'metadata':{'name':'grafana','namespace':'home-observability','annotations':{
             'traefik.ingress.kubernetes.io/router.entrypoints':'websecure',
             'traefik.ingress.kubernetes.io/router.tls':'true',
             'traefik.ingress.kubernetes.io/router.middlewares':'home-observability-grafana-operator-only@kubernetescrd',
             'nail-soup/display-name':'Grafana','nail-soup/probe-access':'network-restricted',
             'nail-soup/description':'Authenticated dashboards and telemetry queries. Native sign-in; operator sources only.',
             'nail-soup/technologies':'grafana,loki,mimir,tempo,alloy'}},
         'spec':{'ingressClassName':'traefik','rules':[{'host':parsed.hostname,'http':{'paths':[
             {'path':'/','pathType':'Prefix','backend':{'service':{'name':'grafana','port':{'number':3000}}}}]}}]}}
    ]}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--origin',required=True)
    parser.add_argument('--operator-network',action='append',default=[])
    parser.add_argument('--operator-networks-json',type=json.loads,default=[])
    args=parser.parse_args()
    try:
        networks=args.operator_networks_json
        if not isinstance(networks,list) or not all(isinstance(n,str) for n in networks):
            raise ValueError('Operator networks must be a JSON array of CIDR strings')
        print(json.dumps(build(args.origin,args.operator_network+networks)))
    except ValueError as error:parser.error(str(error))
