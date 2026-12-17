"""Validated Grafana/Home Access configuration; never accepts credential values."""
import hashlib
import ipaddress
import json
import re
import ssl
from urllib.parse import urlsplit
import uuid


def origin(value):
    if not isinstance(value, str) or any(ord(char) < 33 or ord(char) > 126 for char in value):
        raise ValueError('Use an explicit ASCII HTTPS origin.')
    parsed = urlsplit(value)
    if (parsed.scheme != 'https' or not parsed.hostname or len(parsed.hostname) > 253 or parsed.username or parsed.password
            or parsed.path not in ('', '/') or parsed.query or parsed.fragment
            or not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?', parsed.hostname)
            or any(not part or len(part) > 63 or part.startswith('-') or part.endswith('-')
                   for part in parsed.hostname.split('.'))):
        raise ValueError('Use an HTTPS DNS origin without a path, credentials or query.')
    if parsed.port is not None and not 1 <= parsed.port <= 65535:
        raise ValueError('Invalid origin port.')
    return 'https://' + parsed.netloc


def validate(value):
    fields = {'schema', 'origin', 'issuer', 'clientId', 'issuerAddresses', 'frameOrigins', 'users'}
    if not isinstance(value, dict) or set(value) != fields or type(value['schema']) is not int or value['schema'] != 1:
        raise ValueError('Use the versioned Grafana SSO policy; credentials are separate.')
    result = dict(value, origin=origin(value['origin']), issuer=origin(value['issuer']))
    if result['origin'] == result['issuer']:
        raise ValueError('Grafana and its issuer need distinct origins.')
    if not isinstance(value['clientId'], str) or not re.fullmatch(r'[a-z][a-z0-9-]{0,63}', value['clientId']):
        raise ValueError('Invalid explicit client ID.')
    if not isinstance(value['issuerAddresses'], list) or not 1 <= len(value['issuerAddresses']) <= 8:
        raise ValueError('Specify the exact issuer ingress IPv4 addresses.')
    addresses = []
    for address in value['issuerAddresses']:
        parsed = ipaddress.IPv4Address(address)
        if str(parsed) != address or parsed.is_unspecified or parsed.is_loopback or parsed.is_multicast or parsed.is_link_local:
            raise ValueError('Use exact reachable ingress addresses, not networks or local aliases.')
        addresses.append(address)
    if len(set(addresses)) != len(addresses):
        raise ValueError('Duplicate issuer address.')
    if not isinstance(value['frameOrigins'], list) or len(value['frameOrigins']) > 8:
        raise ValueError('Frame origins must be a bounded list.')
    result['frameOrigins'] = [origin(item) for item in value['frameOrigins']]
    if not isinstance(value['users'], list) or not 1 <= len(value['users']) <= 64:
        raise ValueError('Explicit human subjects and Grafana roles are required.')
    seen = set()
    for user in value['users']:
        if not isinstance(user, dict) or set(user) != {'subject', 'role'}:
            raise ValueError('Specify only the human subject and application role.')
        subject = user['subject']
        if (not isinstance(subject, str) or str(uuid.UUID(subject)) != subject
                or uuid.UUID(subject).int == 0 or subject in seen):
            raise ValueError('Use distinct, non-placeholder canonical subject UUIDs.')
        if user['role'] not in ('Viewer', 'Editor', 'Admin'):
            raise ValueError('Use an explicit organization role; global GrafanaAdmin is not delegated.')
        seen.add(subject)
    return result


def configuration(policy):
    policy = validate(policy)
    # UUID/role validation prevents policy values becoming executable expressions.
    roles = ' || '.join("(sub == '" + user['subject'] + "' && '" + user['role'] + "')" for user in policy['users']) + " || ''"
    return '\n'.join([
        '[auth.generic_oauth]', 'enabled = true', 'name = Home Access',
        'client_id = ' + policy['clientId'],
        'client_secret = $__env{GF_AUTH_GENERIC_OAUTH_CLIENT_SECRET}',
        'scopes = openid profile offline_access',
        'auth_url = ' + policy['issuer'] + '/connect/authorize',
        'token_url = ' + policy['issuer'] + '/connect/token',
        'api_url = ' + policy['issuer'] + '/connect/userinfo',
        'use_pkce = true', 'use_refresh_token = true', 'auto_login = true',
        'validate_id_token = true', 'jwk_set_url = ' + policy['issuer'] + '/.well-known/jwks',
        'tls_client_ca = /etc/grafana/home-access-ca/ca.crt',
        'login_attribute_path = sub', 'name_attribute_path = preferred_username',
        # A non-deliverable compatibility field, never an identity/account-link key.
        "email_attribute_path = join('@', [sub, 'home-access.invalid'])",
        'role_attribute_path = ' + roles, 'role_attribute_strict = true',
        'allow_assign_grafana_admin = false', 'allow_sign_up = true',
        'skip_org_role_sync = false', '',
    ])


def apply(resources, policy, ca_pem, secret_version):
    policy = validate(policy)
    if not isinstance(secret_version, str) or not re.fullmatch(r'[A-Za-z0-9._:-]{1,128}', secret_version):
        raise ValueError('Supply the observed client Secret resourceVersion for rollout pickup.')
    if (not isinstance(ca_pem, str) or len(ca_pem) > 65536 or 'PRIVATE KEY' in ca_pem
            or '-----BEGIN CERTIFICATE-----' not in ca_pem):
        raise ValueError('Supply only the public issuer CA certificate chain.')
    ssl.create_default_context(cadata=ca_pem)
    by_name = {(item['kind'], item['metadata']['name']): item for item in resources}
    config = by_name[('ConfigMap', 'grafana')]
    config['data']['config.yaml'] += '\n' + configuration(policy)
    config['data']['config.yaml'] = config['data']['config.yaml'].replace(
        '[auth]\n', '[auth]\noauth_allow_insecure_email_lookup = false\n')
    deployment = by_name[('Deployment', 'grafana')]
    deployment['metadata'].setdefault('annotations', {})['nail-soup/grafana-sso'] = 'true'
    template = deployment['spec']['template']
    template['metadata']['annotations'].update({
        'checksum/config': hashlib.sha256(json.dumps(config['data']).encode()).hexdigest(),
        'checksum/grafana-sso-policy': hashlib.sha256(json.dumps(policy, sort_keys=True).encode()).hexdigest(),
        'checksum/grafana-sso-ca': hashlib.sha256(ca_pem.encode()).hexdigest(),
        'nail-soup/grafana-oidc-secret-version': secret_version,
    })
    container = template['spec']['containers'][0]
    container['env'].append({'name': 'GF_AUTH_GENERIC_OAUTH_CLIENT_SECRET',
        'valueFrom': {'secretKeyRef': {'name': 'grafana-oidc', 'key': 'client_secret'}}})
    # Grafana's JWKS verifier uses Go's default trust pool separately from the
    # OAuth transport's tls_client_ca. Extend that pool inside this pod only.
    container['env'].append({'name': 'SSL_CERT_DIR',
                             'value': '/etc/ssl/certs:/etc/grafana/home-access-ca'})
    container['volumeMounts'].append({'name': 'home-access-ca', 'mountPath': '/etc/grafana/home-access-ca', 'readOnly': True})
    template['spec']['volumes'].append({'name': 'home-access-ca', 'configMap': {'name': 'grafana-oidc-ca'}})
    namespace = deployment['metadata']['namespace']
    resources.extend([
        {'apiVersion': 'v1', 'kind': 'ConfigMap', 'metadata': {'name': 'grafana-oidc-ca', 'namespace': namespace}, 'data': {'ca.crt': ca_pem}},
        {'apiVersion': 'networking.k8s.io/v1', 'kind': 'NetworkPolicy',
         'metadata': {'name': 'grafana-identity-egress', 'namespace': namespace},
         'spec': {'podSelector': {'matchLabels': {'app': 'grafana'}}, 'policyTypes': ['Egress'], 'egress': [
             {'to': [{'ipBlock': {'cidr': address + '/32'}} for address in policy['issuerAddresses']],
              'ports': [{'protocol': 'TCP', 'port': urlsplit(policy['issuer']).port or 443}]},
             {'to': [{'namespaceSelector': {'matchLabels': {'kubernetes.io/metadata.name': 'kube-system'}},
                      'podSelector': {'matchLabels': {'app.kubernetes.io/name': 'traefik'}}}],
              'ports': [{'protocol': 'TCP', 'port': 8443}]},
         ]}},
    ])
    return resources
