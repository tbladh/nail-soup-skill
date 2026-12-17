"""Prepare private cloud-init files for one headless Pi; never print credentials."""
import argparse
from getpass import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / '.local/pi-dns'


def private_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = path.with_suffix(path.suffix+'.tmp')
    with open(temporary, 'w', opener=lambda p, flags:os.open(p,flags,0o600)) as stream:
        stream.write(data)
    temporary.chmod(0o600)
    temporary.replace(path)


def collect():
    print('Wi-Fi setup for the headless backup-DNS Pi. Nothing is sent to chat.\n'
          'The password is hidden. These credentials will be stored in protected\n'
          'controller files, on the prepared card, and in the encrypted bundle.\n')
    ssid = input('Wi-Fi network name (SSID): ')
    country = input('Wi-Fi country code (two letters): ').strip().upper()
    password = getpass('Wi-Fi password: ')
    confirmation = getpass('Confirm Wi-Fi password: ')
    if not 1 <= len(ssid.encode('utf-8')) <= 32 or not re.fullmatch('[A-Z]{2}', country):
        raise ValueError('Invalid network name length or country code; nothing saved.')
    if password != confirmation:
        raise ValueError('Passwords differ; nothing saved.')
    if not (8 <= len(password.encode('utf-8')) <= 63 or re.fullmatch('[0-9a-fA-F]{64}',password)):
        raise ValueError('Expected a personal Wi-Fi password of 8-63 characters or a 64-digit PSK.')
    private_write(PRIVATE/'wifi.json', json.dumps({'ssid':ssid,'password':password,'country':country})+'\n')
    private_write(PRIVATE/'credentials-ready.json', json.dumps({'ready':True})+'\n')
    print('\nWi-Fi credentials saved privately. You can return to the conversation.')


def seed(hostname, timezone):
    import yaml
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,62}', hostname):
        raise ValueError('Supply a valid site-selected hostname')
    wifi = json.loads((PRIVATE/'wifi.json').read_text())
    public = ROOT/'.local/ssh/nail-soup-automation.pub'
    if not public.is_file():
        expected = subprocess.check_output(['ssh-keygen','-lf',str(public.with_suffix(''))],text=True).split()[1]
        for line in subprocess.check_output(['ssh-add','-L'],text=True).splitlines():
            fingerprint = subprocess.check_output(['ssh-keygen','-lf','-'],input=line+'\n',text=True).split()[1]
            if fingerprint == expected:
                private_write(public,line+'\n')
                break
        if not public.is_file():
            raise ValueError('The matching controller SSH key must be loaded in the agent.')
    key = PRIVATE/'bootstrap_host_ed25519'
    PRIVATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not key.exists():
        subprocess.run(['ssh-keygen','-q','-t','ed25519','-N','','-C',hostname+' bootstrap host','-f',str(key)],check=True)
    key.chmod(0o600)
    if not key.with_suffix('.pub').exists():
        recovered = subprocess.check_output(['ssh-keygen','-y','-f',str(key)],text=True)
        private_write(key.with_suffix('.pub'), recovered)
    cloud = {'hostname':hostname, 'manage_etc_hosts':True, 'timezone':timezone,
             'disable_root':True, 'ssh_pwauth':False, 'ssh_deletekeys':True, 'ssh_genkeytypes':['ed25519'],
             'ssh_keys':{'ed25519_private':key.read_text(),'ed25519_public':key.with_suffix('.pub').read_text().strip()},
             'users':[{'name':'pi-bootstrap','groups':['sudo'],'shell':'/bin/bash','lock_passwd':True,
                       'sudo':['ALL=(ALL) NOPASSWD:ALL'],'ssh_authorized_keys':[public.read_text().strip()]}],
             'package_update':False, 'package_upgrade':False}
    # Independent upstreams prevent bootstrap depending on the primary home DNS.
    network = {'version':2, 'renderer':'networkd', 'wifis':{
        'wlan0':{'dhcp4':True, 'dhcp6':False, 'optional':False, 'regulatory-domain':wifi['country'],
                 'dhcp4-overrides':{'use-dns':False}, 'nameservers':{'addresses':['1.1.1.1','9.9.9.9']},
                 'access-points':{wifi['ssid']:{'password':wifi['password']}}}}}
    private_write(PRIVATE/'seed/user-data', '#cloud-config\n'+yaml.safe_dump(cloud,sort_keys=False))
    private_write(PRIVATE/'seed/network-config', yaml.safe_dump(network,sort_keys=False))
    private_write(PRIVATE/'seed/meta-data', yaml.safe_dump({'instance-id':hostname+'-bootstrap-v1','local-hostname':hostname}))
    parts = key.with_suffix('.pub').read_text().split()
    pin = hostname+'.bootstrap '+parts[0]+' '+parts[1]+'\n'
    private_write(PRIVATE/'known_hosts',pin)
    subprocess.run(['ssh-keygen','-lf',str(key.with_suffix('.pub'))],check=True)
    subprocess.run(['cloud-init','schema','-c',str(PRIVATE/'seed/user-data')],check=True,capture_output=True)
    print('Private cloud-init seed validated. DNS and Kubernetes are not installed.')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['collect','seed'])
    parser.add_argument('--hostname', help='Site-selected backup DNS hostname; required for seed')
    parser.add_argument('--timezone', default='UTC')
    args=parser.parse_args()
    try:
        if args.command=='seed' and not args.hostname:
            parser.error('seed requires --hostname')
        collect() if args.command=='collect' else seed(args.hostname, args.timezone)
    except (ValueError,OSError,subprocess.SubprocessError):
        print('Preparation did not complete. Check the local terminal; no credential values are logged.')
        raise SystemExit(1)
