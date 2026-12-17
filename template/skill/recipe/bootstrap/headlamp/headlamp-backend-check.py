"""Check native authorization over an ephemeral management-only port-forward.

No browser, passwords, bearer tokens or persistent listener. Always stops its own
port-forward; failures leave the existing ingress authentication gate in place.
"""
import socket
import subprocess
import time
import urllib.request
import urllib.error


def main():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    process=subprocess.Popen(['k3s','kubectl','-n','platform-system','port-forward','deployment/headlamp',
                              str(port)+':4466','--address=127.0.0.1'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        deadline=time.monotonic()+30
        while True:
            try:
                urllib.request.urlopen('http://127.0.0.1:'+str(port)+'/',timeout=2).close();break
            except urllib.error.URLError:
                if process.poll() is not None or time.monotonic()>deadline:raise RuntimeError('Management port-forward unavailable')
                time.sleep(.2)
        for headers in ({},{'X-Headlamp-Viewer':'viewer','X-Forwarded-User':'master'}):
            request=urllib.request.Request('http://127.0.0.1:'+str(port)+'/clusters/main/api/v1/nodes',headers=headers)
            try:
                with urllib.request.urlopen(request,timeout=10):pass
                raise AssertionError('Anonymous or forged-header request exposed cluster data')
            except urllib.error.HTTPError as error:
                assert error.code in (401,403), 'Unexpected backend response'
    finally:
        process.terminate()
        try:process.wait(timeout=10)
        except subprocess.TimeoutExpired:process.kill();process.wait(timeout=5)
    print('Native backend rejects anonymous and forged-identity cluster reads; management listener stopped.')


if __name__=='__main__':main()
