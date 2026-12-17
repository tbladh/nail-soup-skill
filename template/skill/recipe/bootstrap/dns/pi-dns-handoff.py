"""Rotate the Pi host identity through a held, pre-pinned bootstrap session."""
import argparse
import json
from pathlib import Path
import re
import select
import subprocess

ROOT=Path(__file__).resolve().parents[2]
PRIVATE=ROOT/'.local/pi-dns'


def ssh(address,user,pin,alias):
    return ['ssh','-o','BatchMode=yes','-o','ConnectTimeout=8','-o','ControlMaster=no','-o','ControlPath=none',
            '-o','StrictHostKeyChecking=yes','-o','HostKeyAlgorithms=ssh-ed25519',
            '-o','UserKnownHostsFile='+str(pin),'-o','GlobalKnownHostsFile=/dev/null',
            '-o','HostKeyAlias='+alias,'-o','IdentitiesOnly=yes','-i',str(ROOT/'.local/ssh/nail-soup-automation'),user+'@'+address]


def main(address, hostname):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", hostname):
        raise ValueError("Invalid backup DNS hostname")
    import ipaddress
    ipaddress.IPv4Address(address)
    old=ssh(address,'pi-bootstrap',PRIVATE/'known_hosts',hostname+'.bootstrap')
    account=ssh(address,'infra-automation',PRIVATE/'known_hosts',hostname+'.bootstrap')
    assert subprocess.check_output(account+['sudo -n id -u'],text=True,timeout=15).strip()=='0'
    held=subprocess.Popen(old+['sudo -n bash -s'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1)
    def send(command):
        held.stdin.write(command+'\n');held.stdin.flush()
    def line():
        # Commands are bounded; on failure the remote EXIT trap restores bootstrap SSH.
        value=held.stdout.readline()
        if not value:raise RuntimeError('Bootstrap recovery channel closed')
        return value.strip()
    send("set -eu; trap 'rm -f /etc/ssh/sshd_config.d/20-nail-soup-hostkey.conf; systemctl reload ssh >/dev/null 2>&1 || true' EXIT")
    send("test -f /etc/ssh/ssh_host_ed25519_permanent_key || ssh-keygen -q -t ed25519 -N '' -f /etc/ssh/ssh_host_ed25519_permanent_key")
    send('cat /etc/ssh/ssh_host_ed25519_permanent_key.pub')
    public=line()
    if not re.fullmatch(r'ssh-ed25519 [A-Za-z0-9+/=]+(?: .*)?',public):raise ValueError('Unexpected public host identity')
    next_pin=PRIVATE/'permanent_known_hosts'
    next_pin.write_text(hostname+'.local '+' '.join(public.split()[:2])+'\n');next_pin.chmod(0o600)
    send("printf '%s\\n' 'HostKey /etc/ssh/ssh_host_ed25519_permanent_key' > /etc/ssh/sshd_config.d/20-nail-soup-hostkey.conf; /usr/sbin/sshd -t; systemctl reload ssh; echo RELOADED")
    assert line()=='RELOADED'
    new=ssh(address,'infra-automation',next_pin,hostname+'.local')
    result=subprocess.check_output(new+['sudo -n id -u; hostname'],text=True,timeout=20)
    if result.splitlines()!=['0',hostname]:
        send('exit 1');raise RuntimeError('Permanent access verification failed')
    # Commit only after a separate new connection has proved the new identity and sudo.
    send('trap - EXIT; usermod -s /usr/sbin/nologin pi-bootstrap; rm -f /home/pi-bootstrap/.ssh/authorized_keys /etc/ssh/ssh_host_ed25519_key /etc/ssh/ssh_host_ed25519_key.pub; echo RETIRED')
    assert line()=='RETIRED'
    send('exit 0');held.stdin.close()
    if held.wait(timeout=15)!=0:raise RuntimeError('Bootstrap cleanup failed')
    pins=ROOT/'config/ssh_known_hosts'
    existing=pins.read_text().splitlines()
    existing=[v for v in existing if not v.startswith(hostname+'.local ')]
    pins.write_text('\n'.join(existing)+'\n'+next_pin.read_text())
    (PRIVATE/'handoff-receipt.json').write_text(json.dumps({'address':address,'permanentUser':'infra-automation','hostPinVerified':True,'bootstrapLoginRetired':True})+'\n')
    print('Permanent SSH identity and sudo verified; bootstrap login retired. Public pin recorded.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('address');parser.add_argument('--hostname',required=True);args=parser.parse_args()
    main(args.address,args.hostname)
