"""Validate site-owned service discovery domains and derive the ordinary default."""
import ipaddress
import json
import re
from urllib.parse import urlsplit


def domain(value):
    if not isinstance(value, str):
        raise ValueError('Service domains must be DNS names.')
    value = value.lower().rstrip('.')
    if (len(value) > 253 or not value or
            any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', part) for part in value.split('.')) or
            ('.' not in value and value != 'local')):
        raise ValueError('Use a bounded DNS domain, without wildcards, URLs or ports.')
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return value
    raise ValueError('Service discovery domains cannot be IP addresses.')


def parse(value):
    if not isinstance(value, list) or not 1 <= len(value) <= 16:
        raise ValueError('Select one to sixteen service discovery domains.')
    result = [domain(item) for item in value]
    if len(set(result)) != len(result):
        raise ValueError('Duplicate service discovery domain.')
    return result


def for_origin(origin, selected=None):
    if not isinstance(origin, str) or any(ord(char) < 33 or ord(char) > 126 for char in origin):
        raise ValueError('Select an ASCII HTTPS Nexus origin without whitespace.')
    url = urlsplit(origin)
    if (url.scheme != 'https' or not url.hostname or url.username or url.password or
            url.path not in ('', '/') or url.query or url.fragment):
        raise ValueError('Select an HTTPS Nexus origin.')
    if url.port is not None and not 1 <= url.port <= 65535:
        raise ValueError('Invalid Nexus origin port.')
    host = domain(url.hostname)
    if '.' not in host:
        raise ValueError('Select a Nexus hostname within the application domain.')
    return parse(selected if selected is not None else list(dict.fromkeys([host.split('.', 1)[1], 'local'])))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('origin')
    parser.add_argument('--domains', type=json.loads)
    args = parser.parse_args()
    print(json.dumps(for_origin(args.origin, args.domains)))
