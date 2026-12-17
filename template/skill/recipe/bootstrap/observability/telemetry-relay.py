"""Write-only LAN telemetry relay for the standalone Pi; no query or proxy API."""
import http.client
import http.server
import json
from pathlib import Path

config=json.loads(Path('/etc/nail-soup-review/telemetry-relay.json').read_text())


class Handler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        targets={'/loki/api/v1/push':('loki',3100),'/api/v1/push':('mimir',9009)}
        if self.client_address[0] not in config['allowed'] or self.path not in targets:
            self.send_error(403);return
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=8*1024*1024:raise ValueError()
            name,port=targets[self.path]
            headers={k:self.headers[k] for k in ('Content-Type','Content-Encoding','X-Prometheus-Remote-Write-Version') if k in self.headers}
            conn=http.client.HTTPConnection(config['services'][name],port,timeout=20)
            conn.request('POST',self.path,self.rfile.read(length),headers)
            response=conn.getresponse();response.read();conn.close()
            self.send_response(response.status);self.send_header('Content-Length','0');self.end_headers()
        except Exception:
            self.send_error(503)

    def log_message(self,*_):pass


http.server.ThreadingHTTPServer((config['bind'],13100),Handler).serve_forever()
