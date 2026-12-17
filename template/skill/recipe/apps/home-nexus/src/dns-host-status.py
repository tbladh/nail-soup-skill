"""LAN-restricted, credential-free status for the standalone DNS host."""
import datetime as dt
import http.server
import json
from pathlib import Path
import platform
import subprocess
import sys
from dns_probe import checks

ADDRESS,EXPECTED=sys.argv[1:3]
PROBE_DOMAIN=sys.argv[3] if len(sys.argv)>3 else 'demo.apps.home.arpa'


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path!='/status.json':self.send_error(404);return
        security={}
        try:security=json.loads(Path('/var/lib/nail-soup-observer/security.json').read_text())
        except (OSError,ValueError):pass
        if not isinstance(security,dict):security={}
        access={}
        try:access=json.loads(Path('/var/lib/nail-soup-observer/access.json').read_text())
        except (OSError,ValueError):pass
        release=dict(line.split('=',1) for line in Path('/etc/os-release').read_text().splitlines() if '=' in line)
        active=subprocess.run(['systemctl','is-active','nail-soup-dns.service'],capture_output=True,text=True,timeout=3).stdout.strip() or 'unknown'
        body=json.dumps({'name':platform.node(),'address':ADDRESS,'role':'Secondary DNS','observedAt':dt.datetime.now(dt.timezone.utc).isoformat(),
                         'os':release.get('PRETTY_NAME','Unknown').strip('"'),'kernel':platform.release(),'architecture':platform.machine(),
                         'service':active,'dns':checks(ADDRESS,EXPECTED,PROBE_DOMAIN),'security':security,'access':access}).encode()
        self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def log_message(self,*_):pass


http.server.ThreadingHTTPServer((ADDRESS,9109),Handler).serve_forever()
