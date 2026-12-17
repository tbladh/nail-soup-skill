"""Relay only a sanitized host report to one dedicated ConfigMap. No host commands."""
import json
import os
from pathlib import Path
import ssl
import time
import urllib.request

while True:
    try:
        # A merge patch updates this node's key, preserving reports from other nodes.
        report = json.loads(Path('/host-status/security.json').read_text())
        try:
            report['access'] = json.loads(Path('/host-status/access.json').read_text())
        except (OSError, ValueError):
            pass
        body = json.dumps({'data': {os.environ['NODE_NAME']: json.dumps(report)}}).encode()
        token = Path('/var/run/secrets/kubernetes.io/serviceaccount/token').read_text().strip()
        req = urllib.request.Request('https://kubernetes.default.svc/api/v1/namespaces/platform-system/configmaps/home-host-security',
                                     data=body, method='PATCH', headers={'Authorization': 'Bearer '+token,
                                     'Content-Type': 'application/merge-patch+json'})
        with urllib.request.urlopen(req, context=ssl.create_default_context(cafile='/var/run/secrets/kubernetes.io/serviceaccount/ca.crt'), timeout=5):
            pass
    except Exception:
        # Retain old evidence with its timestamp; no tokens or raw responses in logs.
        pass
    time.sleep(60)
