"""Resolve public AI URLs from the owning site's non-secret configuration."""
import re


def endpoints(config):
    domain = config.get('apps_domain', 'apps.home.arpa')
    if (not isinstance(domain, str) or len(domain) > 248 or '.' not in domain or
            any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', label)
                for label in domain.split('.'))):
        raise ValueError('Select a valid apps_domain in AI configuration')
    return {'gateway': 'https://llm.' + domain, 'chat': 'https://chat.' + domain}
