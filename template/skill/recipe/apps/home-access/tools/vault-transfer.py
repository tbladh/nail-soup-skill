#!/usr/bin/env python3
"""Export selected vault records to password-encrypted age files; import and offline handoff."""
import argparse
import base64
from datetime import datetime, timezone
import getpass
from html.parser import HTMLParser
import http.cookiejar
import importlib.util
import json
from pathlib import Path
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid

import vault_portable as portable


class Csrf(HTMLParser):
    token = None
    def handle_starttag(self, tag, attributes):
        values = dict(attributes)
        if tag == 'meta' and values.get('name') == 'csrf-token':
            self.token = values.get('content')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class VaultClient:
    def __init__(self, origin, ca=None):
        value = urllib.parse.urlsplit(origin)
        if value.scheme != 'https' or not value.hostname or value.username or value.password or value.path not in ('', '/') or value.query or value.fragment:
            raise portable.PortableError('Supply the exact HTTPS identity origin without a path or embedded credentials.')
        self.origin = origin.rstrip('/')
        self.cookies = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(),
            urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=ca)), urllib.request.HTTPCookieProcessor(self.cookies))
        self.token = None
        self.authenticated = False

    def request(self, path, fields=None, login=False, expected_redirect=None):
        data = None if fields is None else urllib.parse.urlencode(fields).encode()
        request = urllib.request.Request(self.origin + path, data=data, headers={'Cache-Control': 'no-store'})
        if self.token and data is not None:
            request.add_header('X-CSRF-TOKEN', self.token)
        try:
            with self.opener.open(request, timeout=30) as response:
                result = response.read(portable.MAX_BYTES + 1)
                if len(result) > portable.MAX_BYTES:
                    raise portable.PortableError('Vault response exceeds the size limit.')
                return result
        except urllib.error.HTTPError as error:
            if error.code == 302 and error.headers.get('Location') == ('/account' if login else expected_redirect) and (login or expected_redirect):
                return b''
            raise portable.PortableError('Vault request denied or failed (HTTP %s); no response body printed.' % error.code) from None

    def login(self, username=None):
        print('Sign in with a human platform administrator. Enter its login password here; the archive password is a separate later prompt.')
        page = Csrf(); page.feed(self.request('/account/login').decode('utf-8'))
        if not page.token:
            raise portable.PortableError('The identity service did not provide a CSRF challenge.')
        self.token = page.token
        self.request('/account/login', {'username': username or input('Administrator username: '),
            'password': getpass.getpass('Home Access login password: ')}, login=True)
        self.authenticated = True
        page = Csrf(); page.feed(self.request('/vault').decode('utf-8'))
        if not page.token:
            raise portable.PortableError('Human vault sign-in failed.')
        self.token = page.token

    def post(self, operation, fields):
        return portable.loads(self.request('/vault/transfer/' + operation, fields))

    def close(self):
        if not self.authenticated:
            self.cookies.clear(); return
        try:
            self.request('/account/logout', {}, expected_redirect='/account/login')
        except (ValueError, urllib.error.URLError, OSError):
            print('Could not confirm session logout; the bounded server session may remain valid.', file=sys.stderr)
        self.cookies.clear(); self.authenticated = False


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='operation', required=True)
    export = commands.add_parser('export', help='Primary workflow: encrypt selected records on this controller.')
    export.add_argument('--ids', required=True, help='Comma-separated record UUIDs; unlocking dependencies must be selected too.')
    export.add_argument('--profile', choices=['handoff', 'transfer'], default='handoff')
    export.add_argument('--cluster', required=True)
    export.add_argument('--output', type=Path, required=True)
    imp = commands.add_parser('import', help='Preview and explicitly apply migration; offline payloads never uploaded.')
    imp.add_argument('--archive', type=Path, required=True)
    imp.add_argument('--allow-updates', action='store_true')
    imp.add_argument('--apply', action='store_true', help='After preview, ask for explicit confirmation to apply.')
    for item in (export, imp):
        item.add_argument('--origin', required=True)
        item.add_argument('--ca', help='Trusted CA PEM obtained independently; TLS verification cannot be disabled.')
        item.add_argument('--username')
    inspect = commands.add_parser('inspect', help='Decrypt locally and display record IDs/types/counts, never values.')
    inspect.add_argument('--archive', type=Path, required=True)
    restore = commands.add_parser('restore', help='Offline: restore explicitly mapped records to a new private directory.')
    restore.add_argument('--archive', type=Path, required=True)
    restore.add_argument('--cluster', required=True)
    restore.add_argument('--mapping', type=Path, required=True, help='JSON object mapping record UUIDs to selected relative paths.')
    restore.add_argument('--directory', type=Path, required=True)
    restore.add_argument('--include-offline', action='store_true')
    assemble = commands.add_parser('assemble', help='Locally add offline payloads from another encrypted archive.')
    assemble.add_argument('--archive', type=Path, required=True)
    assemble.add_argument('--supplement', type=Path, required=True)
    assemble.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    portable.age_binary()
    if args.operation in {'export', 'assemble'}:
        if not str(args.output).endswith('.secrets.age') or args.output.exists() or args.output.is_symlink():
            raise portable.PortableError('Choose a new output file ending in .secrets.age in a protected directory.')
    if args.operation in {'inspect', 'restore', 'assemble', 'import'}:
        print('Unlock the archive in the age terminal prompt. Its password is independent of your Home Access login.')
        document = portable.decrypt(args.archive)
    if args.operation == 'inspect':
        print(json.dumps({'clusterId': document['clusterId'], 'profile': document['profile'], 'createdAt': document['createdAt'],
            'records': [{'id': r['id'], 'revision': r['revision'], 'kind': r['payload']['kind']} for r in document['records']],
            'offlinePayloads': len(document.get('offlineRecords') or [])}, indent=2))
        return
    if args.operation == 'restore':
        if document['clusterId'] != args.cluster:
            raise portable.PortableError('Archive cluster identifier does not match the explicitly selected target.')
        count = portable.restore(document, portable.loads(portable.read_bounded(args.mapping)), args.directory, args.include_offline)
        print('Restored %s private files. No live target or credential store changed. Verify inventory and pinned trust, then perform a read-only cluster check.' % count)
        return
    if args.operation == 'assemble':
        supplement = portable.decrypt(args.supplement)
        if supplement['clusterId'] != document['clusterId']:
            raise portable.PortableError('Offline supplement belongs to another cluster.')
        portable.encrypt(portable.assemble(document, supplement), args.output)
        return
    client = VaultClient(args.origin, args.ca)
    try:
        client.login(args.username)
        if args.operation == 'export':
            ids = [portable.identifier(value) for value in args.ids.split(',')]
            document = portable.validate(client.post('export', {'ids': ','.join(ids), 'profile': args.profile, 'clusterId': args.cluster}))
            # End the live session before the independent encryption prompts.
            client.close(); client = None
            portable.encrypt(document, args.output)
            print('Encrypted export verified. Offline references are references only; this file is not an identity-service backup.')
        else:
            fields = {'archive': portable.encode(portable.online(document)).decode(), 'allowUpdates': str(args.allow_updates).lower()}
            plan = client.post('import', fields)
            print(json.dumps(plan))
            if args.apply:
                if input('Type IMPORT to approve this preview (anything else cancels): ') != 'IMPORT':
                    raise portable.PortableError('Import cancelled; no records changed.')
                print(json.dumps(client.post('import', dict(fields, approvedPlan=plan['planId']))))
    finally:
        if client:
            client.close()


if __name__ == '__main__':
    try:
        main()
    except portable.PortableError as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1)
    except (ValueError, KeyError, TypeError, OSError, urllib.error.URLError, EOFError) as error:
        # Parser/network exception details can contain imported values or addresses.
        print('Operation failed or cancelled. Check format, target, permissions and connectivity; existing output and source files were preserved.', file=sys.stderr)
        raise SystemExit(1)
    except KeyboardInterrupt:
        print('Cancelled; inspect any private partial restore directory before retrying.', file=sys.stderr)
        raise SystemExit(1)
