"""Validate Wi-Fi input, inspect mounted media and bind Netplan to wireless interfaces."""
import argparse
import json
from pathlib import Path
import re
import stat


def validate_wifi(value):
    if not isinstance(value, dict) or set(value) != {'schema', 'ssid', 'password', 'auth', 'hidden'} or type(value['schema']) is not int or value['schema'] != 1:
        raise ValueError('Unsupported Wi-Fi seed format.')
    ssid, password = value['ssid'], value['password']
    if not isinstance(ssid, str) or not 1 <= len(ssid.encode('utf-8')) <= 32 or any(ord(c) < 32 or ord(c) == 127 for c in ssid):
        raise ValueError('SSID must contain 1–32 UTF-8 bytes with no control characters.')
    if value['auth'] not in ('psk', 'sae') or type(value['hidden']) is not bool:
        raise ValueError('Choose WPA Personal (psk) or WPA3 Personal (sae).')
    if not isinstance(password, str) or any(ord(c) < 32 or ord(c) == 127 for c in password):
        raise ValueError('Wi-Fi password must not contain control characters.')
    valid = (1 if value['auth'] == 'sae' else 8) <= len(password.encode('utf-8')) <= 63
    if value['auth'] == 'psk':
        valid = valid or re.fullmatch(r'[a-fA-F0-9]{64}', password) is not None
    if not valid:
        raise ValueError('Use 8–63 bytes (WPA PSK), 1–63 bytes (SAE), or a 64-digit hexadecimal WPA PSK.')
    return value


def wifi_network(seed, interfaces):
    validate_wifi(seed)
    names = sorted(link.name for link in interfaces.iterdir()
        if (link / 'wireless').exists() or (link / 'phy80211').exists())
    if not names:
        raise ValueError('No wireless interface detected. Keep the disk unmodified; inspect rfkill/driver/firmware, use a supported adapter, or select manual Wi-Fi from the boot menu.')
    access = {'auth': {'key-management': seed['auth'], 'password': seed['password']}}
    if seed['hidden']:
        access['hidden'] = True
    return {'version': 2, 'renderer': 'networkd', 'wifis': {
        name: {'dhcp4': True, 'dhcp4-overrides': {'route-metric': 600}, 'access-points': {seed['ssid']: access}}
        for name in names}}


def inspect_media(root):
    """Return a read-only assessment without reporting a network name or password."""
    assessment = {'wifi_seed': 'unverified', 'credential_currency': 'unverified'}
    try:
        if not (root / 'casper').is_dir():
            return assessment
        seed = root / 'nail-soup-wifi.json'
        try:
            if not stat.S_ISREG(seed.lstat().st_mode):
                return assessment
            with seed.open('rb') as stream:
                data = stream.read(4097)
        except FileNotFoundError:
            assessment['wifi_seed'] = 'absent'
            return assessment
        if len(data) > 4096:
            return assessment
        wifi = validate_wifi(json.loads(data))
        assessment.update(wifi_seed='present', wifi_auth=wifi['auth'], hidden=wifi['hidden'])
    except (OSError, ValueError):
        pass
    return assessment


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Inspect a mounted installer without displaying Wi-Fi credentials.')
    parser.add_argument('--inspect-media', type=Path, required=True, metavar='MOUNT_ROOT')
    print(json.dumps(inspect_media(parser.parse_args().inspect_media)))
