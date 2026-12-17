"""Read-only, deliberately projected cluster status for the LAN nexus."""
import concurrent.futures
import datetime as dt
import hashlib
import http.client
import http.server
import json
import math
import os
from pathlib import Path
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import freshness
import worklist
import review_health
import service_domains

DATA = Path(os.environ.get("PORTAL_DATA", "/app"))
HOST = Path(os.environ.get("PORTAL_HOST_STATUS", "/host-status/status.json"))
HOST_SECURITY_PATH = "/api/v1/namespaces/platform-system/configmaps/home-host-security"
RELEASES = {}
RELEASE_RUN = {}
RELEASE_LOCK = threading.Lock()
RELEASE_CACHE = Path(os.environ.get('PORTAL_RELEASE_CACHE', '/cache/releases.json'))
TOKEN = Path("/var/run/secrets/kubernetes.io/serviceaccount/token")
KUBE_CA = "/var/run/secrets/kubernetes.io/serviceaccount/ca.crt"
PUBLIC_CA = "/certs/root-ca.crt"
SERVICE_DOMAINS = service_domains.parse(json.loads(os.environ.get('PORTAL_SERVICE_DOMAINS', '["apps.home.arpa", "local"]')))
RESOURCES = {
    "nodes": "/api/v1/nodes", "pods": "/api/v1/pods",
    "deployments": "/apis/apps/v1/deployments", "statefulsets": "/apis/apps/v1/statefulsets",
    "daemonsets": "/apis/apps/v1/daemonsets", "jobs": "/apis/batch/v1/jobs",
    "services": "/api/v1/services", "ingresses": "/apis/networking.k8s.io/v1/ingresses",
    "endpoints": "/apis/discovery.k8s.io/v1/endpointslices",
    "volumes": "/api/v1/persistentvolumes", "claims": "/api/v1/persistentvolumeclaims",
    "metrics": "/apis/metrics.k8s.io/v1beta1/nodes",
}
LOCK = threading.Lock()
STATE = {"generatedAt": None, "sources": {}, "nodes": [], "workloads": [], "services": [], "volumes": [], "host": {}}


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def kube(path):
    # Paths come solely from RESOURCES, never from a browser request.
    request = urllib.request.Request("https://kubernetes.default.svc" + path,
                                    headers={"Authorization": "Bearer " + TOKEN.read_text().strip()})
    with urllib.request.urlopen(request, context=ssl.create_default_context(cafile=KUBE_CA), timeout=5) as response:
        return json.load(response)["items"]


def host_security():
    request = urllib.request.Request("https://kubernetes.default.svc" + HOST_SECURITY_PATH,
                                    headers={"Authorization":"Bearer " + TOKEN.read_text().strip()})
    with urllib.request.urlopen(request, context=ssl.create_default_context(cafile=KUBE_CA), timeout=5) as response:
        data = json.load(response).get('data', {})
    return {name:json.loads(value) for name,value in data.items()}


def refresh_releases():
    delay = 0
    try:
        cached = json.loads(RELEASE_CACHE.read_text())
        if isinstance(cached.get('projects'), dict):
            with RELEASE_LOCK:
                RELEASES.update({k:v for k,v in cached['projects'].items() if k in freshness.PROJECTS})
                for data in RELEASES.values():
                    for field in ('releases','advisories'):
                        if data.get(field+'Error'):
                            data.setdefault(field+'AttemptAt', cached.get('attemptedAt'))
                            data.setdefault(field+'FailureSince', cached.get('attemptedAt'))
                RELEASE_RUN.update(lastAttemptAt=cached.get('attemptedAt'),
                                   nextAttemptAt=(dt.datetime.fromisoformat(cached['attemptedAt'])+dt.timedelta(seconds=cached.get('retrySeconds',21600))).isoformat())
            delay = max(0, cached.get('retrySeconds', 6*3600) - freshness.age_hours(cached.get('attemptedAt'))*3600)
            if set(freshness.PROJECTS)-set(RELEASES):
                delay = 0
            if any(data.get('advisoriesSchema')!=freshness.ADVISORY_SCHEMA for data in RELEASES.values()):
                delay = 0
    except (OSError, ValueError, TypeError):
        pass
    if delay:
        time.sleep(delay)
    while True:
        with RELEASE_LOCK:
            previous = dict(RELEASES)
        result = freshness.update_catalog(previous)
        completed = now()
        retry = 3600 if any(v.get('releasesError') or v.get('advisoriesError') for v in result.values()) else 6*3600
        with RELEASE_LOCK:
            RELEASES.clear()
            RELEASES.update(result)
            RELEASE_RUN.update(lastAttemptAt=completed, nextAttemptAt=(dt.datetime.fromisoformat(completed)+dt.timedelta(seconds=retry)).isoformat())
        try:
            temporary = RELEASE_CACHE.with_suffix('.tmp')
            temporary.write_text(json.dumps({'attemptedAt':now(), 'retrySeconds':retry, 'projects':result}))
            temporary.replace(RELEASE_CACHE)
        except OSError:
            # The live assessment remains available, and timestamps still disclose age.
            pass
        time.sleep(retry)


def meta(item):
    m = item.get("metadata", {})
    return {"name": m.get("name", ""), "namespace": m.get("namespace", "default")}


def condition(item, name):
    return next((c.get("status") == "True" for c in item.get("status", {}).get("conditions", []) if c["type"] == name), False)


def project_pod(p):
    owner = next(iter(p.get("metadata", {}).get("ownerReferences", [])), {})
    return {**meta(p), "owner": owner.get("name", "Standalone pod"),
            "uid": p.get('metadata',{}).get('uid'),
            "node": p.get("spec", {}).get("nodeName", "Pending"),
            "phase": p.get("status", {}).get("phase", "Unknown"), "ready": condition(p, "Ready"),
            "images": [c.get('image', '') for c in p.get('spec', {}).get('containers', [])],
            "imageIDs": [c.get('imageID', '') for c in p.get('status', {}).get('containerStatuses', [])],
            "containerStates": [{'name':c.get('name'),'waitingReason':c.get('state',{}).get('waiting',{}).get('reason'),
                                 'lastTerminationReason':c.get('lastState',{}).get('terminated',{}).get('reason'),
                                 'lastExitCode':c.get('lastState',{}).get('terminated',{}).get('exitCode')}
                                for c in p.get('status',{}).get('containerStatuses',[])],
            "restarts": sum(c.get("restartCount", 0) for c in p.get("status", {}).get("containerStatuses", []))}


def project_node(item, metrics):
    status = item.get("status", {})
    info = status.get("nodeInfo", {})
    labels = item.get("metadata", {}).get("labels", {})
    return {**meta(item), "ready": condition(item, "Ready"),
            "role": "control plane" if "node-role.kubernetes.io/control-plane" in labels else "worker",
            "capacity": status.get("capacity", {}), "allocatable": status.get("allocatable", {}),
            "usage": metrics.get(item["metadata"]["name"], {}),
            "os": info.get("osImage"), "architecture": info.get("architecture"),
            "kernel": info.get("kernelVersion"), "kubernetes": info.get("kubeletVersion"),
            "runtime": info.get("containerRuntimeVersion"),
            "pressures": [c["type"] for c in status.get("conditions", []) if c["type"].endswith("Pressure") and c["status"] == "True"]}


def project_workload(item, kind, pods):
    status, spec = item.get("status", {}), item.get("spec", {})
    selector = spec.get("selector", {}).get("matchLabels", {})
    ns = item["metadata"].get("namespace", "default")
    matching = [p for p in pods if p["metadata"].get("namespace") == ns and selector and
                all(p["metadata"].get("labels", {}).get(k) == v for k, v in selector.items())]
    if kind == "DaemonSet":
        desired, ready = status.get("desiredNumberScheduled", 0), status.get("numberReady", 0)
    elif kind == "Job":
        desired, ready = spec.get("completions", 1), status.get("succeeded", 0)
    else:
        desired, ready = spec.get("replicas", 1), status.get("readyReplicas", 0)
    generation_current = kind == "Job" or status.get("observedGeneration", 0) >= item["metadata"].get("generation", 1)
    images = [c["image"] for c in spec.get("template", {}).get("spec", {}).get("containers", [])]
    return {**meta(item), "kind": kind, "desired": desired, "ready": ready,
            "healthy": generation_current and ready >= desired, "images": images,
            "pods": [project_pod(p) for p in matching]}


def probe(url, authenticated=False, network_restricted=False):
    connection = None
    try:
        target = urllib.parse.urlsplit(url)
        certificate = {}
        if target.scheme == "https":
            connection = http.client.HTTPSConnection(target.hostname, target.port or 443,
                                                    context=ssl.create_default_context(cafile=PUBLIC_CA), timeout=3)
            connection.connect()
            expiry = ssl.cert_time_to_seconds(connection.sock.getpeercert()["notAfter"])
            certificate = {"certificateExpiresAt": dt.datetime.fromtimestamp(expiry, dt.timezone.utc).isoformat(),
                           "certificateDaysRemaining": int((expiry - time.time()) / 86400)}
        else:
            connection = http.client.HTTPConnection(target.hostname, target.port or 80, timeout=3)
        connection.request("HEAD", target.path or "/")
        response = connection.getresponse()
        code = response.status
        if code == 405:
            # Some API servers implement GET but deliberately reject HEAD.
            response.read()
            connection.request("GET", target.path or "/")
            code = connection.getresponse().status
        protected = (code == 401 and authenticated) or (code == 403 and network_restricted)
        state = "protected" if protected else "up" if 200 <= code < 400 else "down"
        return {"state": state, "code": code, "checkedAt": now(),
                "applicationResponseVerified": 200 <= code < 400, **certificate}
    except (OSError, ValueError, KeyError, http.client.HTTPException):
        return {"state": "unreachable", "code": None, "checkedAt": now()}
    finally:
        if connection:
            connection.close()


def project_services(ingresses, endpoints):
    routes = {}
    for ingress in ingresses:
        namespace = ingress["metadata"].get("namespace", "default")
        annotations = ingress["metadata"].get("annotations", {})
        secure = "websecure" in annotations.get("traefik.ingress.kubernetes.io/router.entrypoints", "") or bool(ingress.get("spec", {}).get("tls"))
        for rule in ingress.get("spec", {}).get("rules", []):
            host = rule.get("host", "")
            # Only the selected site's naming zones; retain the bounded probe surface.
            try:
                host = service_domains.domain(host)
            except ValueError:
                continue
            if not any(host == zone or host.endswith('.'+zone) for zone in SERVICE_DOMAINS):
                continue
            for path in rule.get("http", {}).get("paths", []):
                service = path.get("backend", {}).get("service", {}).get("name")
                if not service:
                    continue
                key = (namespace, service)
                item = routes.setdefault(key, {"name": service, "namespace": namespace, "urls": [], "readyEndpoints": 0})
                if annotations.get("nail-soup/probe-access") == "network-restricted":
                    item["networkRestricted"] = True
                for key_name in ("display-name", "description", "technologies"):
                    if annotations.get("nail-soup/" + key_name):
                        item[key_name] = annotations["nail-soup/" + key_name][:500]
                url = ("https://" if secure else "http://") + host + path.get("path", "/")
                if url not in item["urls"]:
                    item["urls"].append(url)
    for (namespace, service), item in routes.items():
        item["readyEndpoints"] = sum(1 for e in endpoints if e["metadata"].get("namespace") == namespace and
                                     e["metadata"].get("labels", {}).get("kubernetes.io/service-name") == service
                                     for endpoint in e.get("endpoints", []) if endpoint.get("conditions", {}).get("ready") is True)
        def rank(url):
            host = urllib.parse.urlsplit(url).hostname
            zone = next(i for i, value in enumerate(SERVICE_DOMAINS) if host == value or host.endswith('.'+value))
            return zone, not url.startswith('https:'), url
        item["urls"].sort(key=rank)
        item["primaryUrl"] = item["urls"][0]
        item["authenticated"] = service == "headlamp"
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(probe, item["primaryUrl"], item["authenticated"], item.get("networkRestricted", False)): item for item in routes.values()}
        for future, item in futures.items():
            item["probe"] = future.result()
    return sorted(routes.values(), key=lambda item: (item["namespace"], item["name"]))


def collect(cache, sources):
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        pending = {key: pool.submit(kube, path) for key, path in RESOURCES.items()}
        for key, future in pending.items():
            try:
                cache[key] = future.result()
                sources[key] = {"ok": True, "observedAt": now()}
            except Exception:
                sources[key] = {"ok": False, "observedAt": sources.get(key, {}).get("observedAt"), "error": "Read unavailable; any retained data may be stale"}
    metrics = {m["metadata"]["name"]: {"cpu": m.get("usage", {}).get("cpu"), "memory": m.get("usage", {}).get("memory"), "timestamp": m.get("timestamp")}
               for m in cache.get("metrics", [])}
    snapshot = {"generatedAt": now(), "sources": dict(sources),
                "nodes": [project_node(n, metrics) for n in cache.get("nodes", [])],
                "pods": [project_pod(p) for p in cache.get("pods", [])],
                "workloads": [project_workload(w, kind, cache.get("pods", [])) for key, kind in
                              [("deployments", "Deployment"), ("statefulsets", "StatefulSet"), ("daemonsets", "DaemonSet"), ("jobs", "Job")]
                              for w in cache.get(key, [])],
                "services": project_services(cache.get("ingresses", []), cache.get("endpoints", [])),
                "volumes": [{**meta(v), "phase": v.get("status", {}).get("phase"),
                             "capacity": v.get("spec", {}).get("capacity", {}).get("storage"),
                             "storageClass": v.get("spec", {}).get("storageClassName"),
                             "reclaimPolicy": v.get("spec", {}).get("persistentVolumeReclaimPolicy")}
                            for v in cache.get("volumes", [])]}
    try:
        snapshot["host"] = json.loads(HOST.read_text())
    except (OSError, ValueError):
        snapshot["host"] = {"error": "Host observations unavailable"}
    if os.environ.get('PORTAL_LAN_DNS') == 'disabled':
        snapshot['host']['dns'] = {'configured': False}
    try:
        reports = host_security()
    except Exception:
        reports = {}
    snapshot['standaloneHosts'] = []
    try:
        resolvers = json.loads((DATA/'dns-resolvers.json').read_text())
    except (OSError,ValueError):
        resolvers = []
    for resolver in resolvers:
        try:
            with urllib.request.urlopen(resolver['statusUrl'],timeout=10) as response:
                observation = json.load(response)
            # Project only fixed fields; this endpoint never supplies browser URLs or commands.
            host = {key:observation.get(key) for key in ('observedAt','os','kernel','architecture','service','dns','access')}
            host.update(name=resolver['name'],address=resolver['address'],role=resolver['role'],available=True)
            evidence = observation.get('security', {})
            reports[host['name']] = evidence if isinstance(evidence, dict) else {}
            snapshot['standaloneHosts'].append(host)
        except Exception:
            snapshot['standaloneHosts'].append({**resolver,'available':False,'dns':{},'os':'Unavailable'})
    with RELEASE_LOCK:
        releases = dict(RELEASES)
        collection = dict(RELEASE_RUN)
    snapshot['security'] = freshness.assess(snapshot, releases, reports, collection)
    try:
        snapshot['security']['workItems'] = worklist.reconcile(snapshot, snapshot['security'])
        snapshot['security']['workflowStore'] = 'available'
    except (OSError, worklist.sqlite3.Error):
        snapshot['security']['workItems'] = [{**row, 'status':'open', 'assignee':None,
            'blocker':None, 'verification':None, 'workflowOrigin':'not persisted'}
            for row in worklist.candidates(snapshot, snapshot['security']) if row['assessment'] != 'current']
        snapshot['security']['workflowStore'] = 'unavailable; workflow transitions cannot be relied on'
    snapshot['briefing'] = freshness.briefing(snapshot, snapshot['security'])
    # Only the host's periodic service creates reports or invokes the model.
    try:
        snapshot['review'] = json.loads((HOST.parent/'review.json').read_text())
        if snapshot['review'].get('reviewSchema')!=4:
            snapshot['review']={'status':'pending','author':'agent','text':'Waiting for a review using the current evidence and output checks.'}
        snapshot['review']['stale'] = freshness.age_hours(snapshot['review'].get('generatedAt')) > 2
    except (OSError, ValueError):
        snapshot['review'] = {'status':'pending','author':'agent','text':'No review has been published.'}
    try:
        snapshot['review']['attempt'] = json.loads((HOST.parent/'review-status.json').read_text())
    except (OSError, ValueError):
        pass
    if os.environ.get('PORTAL_REVIEW') == 'disabled':
        snapshot['review'] = {'status': 'disabled'}
    else:
        snapshot['review']=review_health.project(snapshot['review'],snapshot['review'].get('attempt'))
    try:
        snapshot['observability']=json.loads((HOST.parent/'observability.json').read_text())
        snapshot['observability']['stale']=freshness.age_hours(snapshot['observability'].get('generatedAt'))>3/60
    except (OSError,ValueError):
        snapshot['observability']={'points':[],'stale':True,'origin':'algorithmic'}
    return snapshot


def refresh():
    cache, sources = {}, {}
    while True:
        start = time.monotonic()
        try:
            snapshot = collect(cache, sources)
            with LOCK:
                STATE.clear()
                STATE.update(snapshot)
        except Exception:
            # Keep the prior timestamp: clients visibly mark it stale, rather than
            # publishing an empty healthy cluster or permanently killing the loop.
            pass
        time.sleep(max(1, 15 - (time.monotonic() - start)))


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        if path == "/healthz":
            return self.send_json({"ok": True})
        if path == "/api/snapshot":
            with LOCK:
                payload = dict(STATE)
            return self.send_json(payload)
        if path in ('/api/security', '/api/briefing', '/api/briefing.txt'):
            with LOCK:
                payload = dict(STATE.get('security' if path == '/api/security' else 'briefing', {}))
            if path != '/api/security':
                try:
                    payload = json.loads((HOST.parent/'review-packet.json').read_text())
                except (OSError, ValueError):
                    pass
            if not payload:
                return self.send_json({'error':'First observation pending'}, 503)
            payload['stale'] = freshness.age_hours(payload.get('generatedAt')) > (2 if payload.get('id') else 45/3600)
            if path != '/api/security' and payload['stale']:
                payload['text'] = 'WARNING: cluster observations are stale.\n'+payload['text']
                payload['characters'] = len(payload['text'])
                payload['estimatedTokens'] = math.ceil(len(payload['text'])/2.5)
            if path.endswith('.txt'):
                return self.send_body(payload['text'].encode(), 'text/plain; charset=utf-8')
            return self.send_json(payload)
        if path == '/api/review':
            with LOCK:
                return self.send_json(dict(STATE.get('review', {'status':'pending'})))
        if path in ('/api/review-input','/api/review-input.txt'):
            try:
                payload=json.loads((HOST.parent/'review-input.json').read_text())
                expected=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get('reportId',[payload['id']])[0]
                if expected!=payload['id']:return self.send_json({'error':'Requested review input is not the currently published revision'},409)
                evidence_id=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get('evidenceId',[None])[0]
                if evidence_id:
                    evidence=next((e for e in payload.get('evidence',[]) if e.get('id')==evidence_id),None)
                    if evidence is None:return self.send_json({'error':'Evidence reference not found in this report'},404)
                    selected={'reportId':payload['id'],'generatedAt':payload['generatedAt'],
                              'windowStart':payload.get('windowStart'),'windowEnd':payload.get('windowEnd'),'evidence':evidence}
                    if path.endswith('.txt'):
                        return self.send_body((evidence['kind']+'\n\n'+json.dumps(selected,ensure_ascii=False,indent=2)+'\n').encode(),'text/plain; charset=utf-8')
                    return self.send_json(selected)
                if path.endswith('.txt'):return self.send_body(payload['text'].encode(),'text/plain; charset=utf-8')
                return self.send_json(payload)
            except (OSError,ValueError,KeyError):
                return self.send_json({'error':'Accepted review input unavailable'},503)
        if path in ("/api/catalog", "/api/configs"):
            filename = "catalog.json" if path.endswith("catalog") else "configs.json"
            try:
                return self.send_json(json.loads((DATA / filename).read_text()))
            except (OSError, ValueError):
                return self.send_json({"error": "Content unavailable"}, 503)
        self.send_json({"error": "Not found"}, 404)

    def send_json(self, payload, status=200):
        body = json.dumps(payload).encode()
        return self.send_body(body, 'application/json; charset=utf-8', status)

    def send_body(self, body, content_type, status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    threading.Thread(target=refresh_releases, daemon=True).start()
    threading.Thread(target=refresh, daemon=True).start()
    # Only nginx in this pod can reach the API listener; it is not a general API proxy.
    http.server.ThreadingHTTPServer(("127.0.0.1", 8090), Handler).serve_forever()
