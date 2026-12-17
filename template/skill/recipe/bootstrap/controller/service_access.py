"""Site-scoped Windows credentials, private reveal and bounded HTTPS checks.

Called by owning service helpers. Imports refuse to
replace a scoped record unless --replace is explicit. Verification never follows
redirects or prints response bodies. TLS uses the selected CA or system trust.
"""
import argparse
import base64
import hashlib
import json
import re
import ssl
import subprocess
import sys
import urllib.request
from urllib.parse import urlsplit

from controller_secrets import credential_prefix


def origin(value):
    parsed = urlsplit(value)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or
            parsed.password or parsed.path not in ('', '/') or parsed.query or
            parsed.fragment or any(c.isspace() for c in value)):
        raise ValueError('Provide an HTTPS origin without a path or credentials')
    port = parsed.port
    host = parsed.hostname.lower()
    if ':' in host:
        host = '[' + host + ']'
    return 'https://' + host + (':' + str(port) if port and port != 443 else '')


def service_key(site, address, family):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,62}', site):
        raise ValueError('Use a lowercase site identifier')
    prefix = credential_prefix(site)
    return prefix + family + '/' + site + '/' + hashlib.sha256(origin(address).encode()).hexdigest()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('Service redirected the verification request')


def verify(address, account, secret, protocol, ca_file=None):
    address = origin(address)
    headers = {'Accept': 'application/json'}
    body = None
    if protocol == 'grafana':
        path = '/api/user'
        headers['Authorization'] = 'Basic ' + base64.b64encode((account + ':' + secret).encode()).decode()
    elif protocol == 'coding':
        path = '/v1/models'
        headers['Authorization'] = 'Bearer ' + secret
    elif protocol == 'chat':
        path = '/api/v1/auths/signin'
        headers['Content-Type'] = 'application/json'
        body = json.dumps({'email': account, 'password': secret}).encode()
    else:
        raise ValueError('Use manual reveal for this service')
    opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(
        context=ssl.create_default_context(cafile=ca_file)))
    with opener.open(urllib.request.Request(address + path, data=body, headers=headers), timeout=20) as response:
        result = json.loads(response.read(1024 * 1024))
    if protocol == 'grafana' and result.get('login') != account:
        raise ValueError('Account mismatch')
    if protocol == 'chat' and (not result.get('token') or result.get('email') != account):
        raise ValueError('Account mismatch')
    if protocol == 'coding' and not isinstance(result.get('data'), list):
        raise ValueError('Unexpected catalogue response')


def reveal(site, address, account, secret):
    import tkinter as tk
    window = tk.Tk()
    window.title('Nail Soup credential')
    tk.Label(window, text=site + '\n' + address + '\n' + account).pack(padx=20, pady=10)
    entry = tk.Entry(window, show='*', width=60)
    entry.insert(0, secret)
    entry.configure(state='readonly')
    entry.pack(padx=20, pady=10)
    def toggle():
        entry.configure(show='' if entry.cget('show') else '*')
    tk.Button(window, text='Reveal / hide', command=toggle).pack()
    tk.Button(window, text='Close', command=window.destroy).pack(pady=10)
    window.after(60000, window.destroy)
    window.mainloop()


def main(family, fields):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', required=True)
    parser.add_argument('--origin', required=True)
    parser.add_argument('--account', required=True)
    parser.add_argument('--credential', choices=fields, required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--install-from-controller', action='store_true')
    action.add_argument('--verify', action='store_true')
    action.add_argument('--show', action='store_true', help='Open a masked local dialog')
    parser.add_argument('--controller-credentials')
    parser.add_argument('--distribution', default='Ubuntu')
    parser.add_argument('--ca-file')
    parser.add_argument('--replace', action='store_true')
    args = parser.parse_args()
    step = 'input validation'
    try:
        address = origin(args.origin)
        service = service_key(args.site, address, family)
        if not args.account or ':' in args.account or any(ord(c) < 32 for c in args.account):
            raise ValueError('Invalid account')
        if sys.platform != 'win32':
            raise ValueError('Use Windows Python on the administration account')
        from keyring.backends.Windows import WinVaultKeyring
        vault = WinVaultKeyring()
        label = args.credential + '/' + args.account
        field, protocol = fields[args.credential]
        if args.install_from_controller:
            step = 'credential import (existing entries require --replace)'
            if vault.get_password(service, label) is not None and not args.replace:
                raise ValueError('Credential exists; use --replace for an intentional update')
            step = 'protected WSL credential read'
            if not args.controller_credentials or not args.controller_credentials.startswith('/'):
                raise ValueError('Provide the absolute WSL credential-file path')
            result = subprocess.run(['wsl', '-d', args.distribution, '--', 'cat', '--',
                                     args.controller_credentials], capture_output=True, check=True)
            secret = json.loads(result.stdout)[field]
            if not isinstance(secret, str) or not secret:
                raise ValueError('Credential is absent')
            vault.set_password(service, label, secret)
            print('Credential stored for ' + args.site + ' ' + address + ' ' + args.account)
        else:
            step = 'site credential lookup (import first)'
            secret = vault.get_password(service, label)
            if not secret:
                raise ValueError('Scoped credential is absent; import explicitly')
            if args.show:
                step = 'local reveal dialog'
                reveal(args.site, address, args.account, secret)
            else:
                step = 'HTTPS service verification (check identity, endpoint and CA trust)'
                verify(address, args.account, secret, protocol, args.ca_file)
                print('Access verified for ' + args.site + ' ' + address + ' ' + args.account)
    except Exception:
        # Exception messages, response bodies and subprocess output may contain secrets.
        raise SystemExit('Access operation failed during ' + step + '. Retry with the correct site inputs in the protected operator environment.') from None
