"""Read-only smoke checks for the deployed nexus, with normal CA validation."""
import argparse
import datetime as dt
import json
import ssl
import urllib.error
import urllib.request


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="https://home.apps.home.arpa")
    parser.add_argument("--ca", default=".local/site-ca/root-ca.crt")
    parser.add_argument("--require-secondary-dns", action="store_true")
    parser.add_argument("--expect-login", action="store_true", help="Verify anonymous pages/APIs are denied; use management loopback for full backend checks.")
    args = parser.parse_args()
    context = ssl.create_default_context(cafile=args.ca)

    if args.expect_login:
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *args, **kwargs): return None
        opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=context))
        for path in ('/','/home.html','/status.js','/api/snapshot','/api/security','/api/configs','/api/review-input.txt'):
            try:
                opener.open(args.url.rstrip('/')+path, timeout=10)
                raise AssertionError('Anonymous content exposed: '+path)
            except urllib.error.HTTPError as error:
                assert error.code in (302, 401, 403), (path,error.code)
        print('Anonymous Nexus pages, assets and APIs require login.')
        return

    def get(path):
        with urllib.request.urlopen(args.url.rstrip("/") + path, context=context, timeout=10) as response:
            return response.read()

    snapshot = json.loads(get("/api/snapshot"))
    assert snapshot["generatedAt"], "No snapshot yet"
    now = dt.datetime.now(dt.timezone.utc)
    assert (now - dt.datetime.fromisoformat(snapshot["generatedAt"])).total_seconds() < 45, "Snapshot stale"
    assert all(v["ok"] for v in snapshot["sources"].values()), "Some API sources unavailable"
    assert snapshot["nodes"] and all(n["ready"] for n in snapshot["nodes"]), "Node not Ready"
    assert (now - dt.datetime.fromisoformat(snapshot["host"]["observedAt"])).total_seconds() < 90, "Host observations stale"
    assert snapshot["host"]["dns"]["udp"] and snapshot["host"]["dns"]["tcp"] and snapshot["host"]["dns"]["upstream"], "DNS check failed"
    if args.require_secondary_dns:
        standalone = snapshot.get('standaloneHosts', [])
        assert standalone, 'No standalone DNS host observations'
        for host in standalone:
            assert host.get('available') and host.get('service') == 'active', 'Secondary DNS service unavailable'
            assert (now - dt.datetime.fromisoformat(host['observedAt'])).total_seconds() < 90, 'Secondary DNS observations stale'
            assert all(host.get('dns', {}).get(k) for k in ('udp','tcp','publicLookup')), 'Secondary DNS checks failed'
            assert host['name'] not in {n['name'] for n in snapshot['nodes']}, 'Standalone DNS counted as a cluster node'
    assert {"home-portal", "headlamp", "trust-downloads", "echo"} <= {s["name"] for s in snapshot["services"]}
    assert all(s["probe"]["state"] in ("up", "protected") for s in snapshot["services"]), "An endpoint check failed"
    catalogue = json.loads(get("/api/catalog"))
    configs = json.loads(get("/api/configs"))
    paths = {f["path"] for f in configs["files"]}
    assert all(t["config"] in paths and t["website"].startswith("https://") and "wikipedia.org/wiki/" in t["wikipedia"] for t in catalogue)
    assert not any(".local/" in path or path.endswith(".secrets.json") for path in paths)
    assert "PRIVATE KEY-----" not in get("/api/snapshot").decode()
    assert b"Infrastructure nexus" in get("/")
    assert b"architecture" in get("/status.js") and b".sidebar" in get("/home.css")
    security = json.loads(get('/api/security'))
    assert not security['stale'], 'Security snapshot stale'
    assert security['items'] and 'unknown' in security['counts']
    assert any(i['component']=='Ubuntu packages' and i.get('checkedAt') for i in security['items'])
    assert security.get('workflowStore') == 'available', 'Remediation workflow persistence unavailable'
    tasks = security.get('workItems')
    assert isinstance(tasks, list), 'Backend work list unavailable'
    assert len({i['id'] for i in tasks}) == len(tasks), 'Duplicate work item IDs'
    assert all(i['evidenceOrigin'] == 'algorithmic' and i['id'].startswith('SEC-') for i in tasks)
    assert all(i['status'] in ('open','in-progress','blocked','closed') for i in tasks)
    assert b'data-nav="security"' in get('/') and b'id="security-notice"' not in get('/')
    briefing = json.loads(get('/api/briefing'))
    assert not briefing['stale'] and briefing['estimatedTokens'] > 0
    if briefing.get('id'):
        assert briefing['coverage'] and briefing['evidence'] and 'BEGIN OBSERVATIONS' in briefing['text']
        review=json.loads(get('/api/review'))
        assert review.get('author')=='agent' and review.get('healthEvidence') is False
        assert review.get('reportId') and isinstance(review.get('evidenceIds'),list)
        assert json.loads(get('/api/review-input'))['id']==review['reportId']
    else:
        assert 'Coverage:' in briefing['text'] and 'Snapshot:' in briefing['text']
    assert get('/api/briefing.txt').startswith(b'HOME CLUSTER')
    for path in ("/api/secrets", "/api/config?path=.local/fleet-inventory.json", "/.local/fleet-inventory.json"):
        try:
            get(path)
            raise AssertionError("Unexpected readable path: " + path)
        except urllib.error.HTTPError as error:
            assert error.code == 404
    for path in ('/api/snapshot','/api/security','/api/briefing','/api/briefing.txt','/api/review','/api/review-input','/api/review-input.txt'):
        try:
            urllib.request.urlopen(urllib.request.Request(args.url.rstrip("/") + path, data=b"", method="POST"), context=context, timeout=5)
            raise AssertionError("POST should be denied")
        except urllib.error.HTTPError as error:
            assert error.code == 403
    print(f"Live checks passed: {len(snapshot['nodes'])} nodes, {len(snapshot['workloads'])} workload controllers, "
          f"{len(snapshot['services'])} web services, {len(catalogue)} technologies, {len(paths)} source files.")


if __name__ == "__main__":
    main()
