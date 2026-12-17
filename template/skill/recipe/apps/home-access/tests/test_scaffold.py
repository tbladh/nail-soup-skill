"""Black-box readiness/exposure checks against a real isolated Kestrel process.

Build first (tools/check.py does this). These are scaffold smoke checks, not
authentication, authorization, encryption or recovery coverage.
"""
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import threading
import time
import unittest
import urllib.error
import urllib.request

APP = Path(__file__).resolve().parents[1]


class ScaffoldBoundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.process = subprocess.Popen(
            ['dotnet', str(APP/'src/HomeAccess/bin/Debug/net10.0/HomeAccess.dll'),
             '--urls', 'http://127.0.0.1:0'], cwd=APP/'src/HomeAccess',
            env=dict(os.environ, ASPNETCORE_ENVIRONMENT='Production'),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        cls.addClassCleanup(cls.stop_host)
        messages = queue.Queue()

        def capture():
            for line in cls.process.stdout:
                messages.put(line)

        cls.reader = threading.Thread(target=capture, daemon=True)
        cls.reader.start()
        deadline = time.monotonic()+20
        while time.monotonic() < deadline:
            try:
                line = messages.get(timeout=0.5)
            except queue.Empty:
                if cls.process.poll() is not None:
                    raise RuntimeError('Scaffold host exited before listening')
                continue
            match = re.search(r'Now listening on: (http://127\.0\.0\.1:\d+)', line)
            if match:
                cls.base = match.group(1)
                return
        raise RuntimeError('Scaffold host did not become available within 20 seconds')

    @classmethod
    def stop_host(cls):
        cls.process.terminate()
        try:
            cls.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.process.kill()
            cls.process.wait(timeout=5)
        cls.reader.join(timeout=2)
        cls.process.stdout.close()

    def request(self, path):
        try:
            return urllib.request.urlopen(self.base+path, timeout=5)
        except urllib.error.HTTPError as error:
            return error

    def test_running_scaffold_is_live_but_not_ready_for_real_traffic(self):
        with self.request('/health/live') as response:
            self.assertEqual(response.status, 200)
        with self.request('/health/ready') as response:
            self.assertEqual(response.status, 503)
            self.assertIn('no-store', response.headers['Cache-Control'])

    def test_scaffold_exposes_no_placeholder_identity_or_secret_api(self):
        for path in ['/api/secrets', '/connect/token', '/.well-known/openid-configuration']:
            with self.subTest(path=path), self.request(path) as response:
                self.assertEqual(response.status, 404)
        with self.request('/') as response:
            status = json.load(response)
            self.assertFalse(status['identityAvailable'])
            self.assertFalse(status['vaultAvailable'])
            self.assertFalse(status['agentOperationsAvailable'])
