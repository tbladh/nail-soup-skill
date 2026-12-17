"""Interactive account provisioning through the inventory's pinned management SSH.

Run on the authorized Linux controller with its existing SSH agent loaded. Passwords
are entered directly into the remote TTY and are never subprocess arguments.
"""
import argparse
import json
from pathlib import Path
import shlex
import subprocess
import sys
import uuid


def inventory_path_value(value, inventory):
    # ansible-inventory exports these expressions without templating them. Resolve
    # only the supported inventory-relative path variable, never arbitrary Jinja.
    value = value.replace('{{ inventory_dir }}', str(inventory.resolve().parent))
    value = value.replace('{{inventory_dir}}', str(inventory.resolve().parent))
    if '{{' in value or '{%' in value:
        raise ValueError('Unresolved inventory expression in SSH configuration; use explicit paths.')
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--subject', required=True, type=uuid.UUID)
    parser.add_argument('--operation', required=True, choices=[
        'bootstrap-operator', 'enroll-household', 'enroll-administrator', 'recover-operator'])
    args = parser.parse_args()
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise SystemExit('Open a protected interactive terminal; do not pipe account input.')
    inventory = json.loads(subprocess.check_output(['ansible-inventory', '-i', str(args.inventory.resolve()), '--list'], text=True))
    hosts = inventory.get('control', {}).get('hosts', [])
    if len(hosts) != 1:
        raise SystemExit('Resolve exactly one control host before provisioning.')
    host = hosts[0]
    settings = inventory['_meta']['hostvars'][host]
    key = settings.get('ansible_ssh_private_key_file')
    if not key:
        raise SystemExit('The inventory must reference its existing automation key.')
    ssh = ['ssh', '-tt', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
           '-o', 'IdentitiesOnly=yes', '-o', 'ConnectTimeout=10', '-o', 'ControlMaster=no',
           '-o', 'ControlPath=none', '-i', str(Path(inventory_path_value(key, args.inventory)).expanduser()),
           '-p', str(settings.get('ansible_port', 22))]
    for field in ('ansible_ssh_common_args', 'ansible_ssh_extra_args'):
        ssh.extend(shlex.split(inventory_path_value(settings.get(field, ''), args.inventory)))
    ssh.append(settings['ansible_user']+'@'+settings.get('ansible_host', host))
    remote = ['sudo', '-n', 'k3s', 'kubectl', '-n', 'home-access', 'exec', '-it',
              'deployment/home-access', '-c', 'identity', '--', 'dotnet', '/app/HomeAccess.dll',
              '--operation', args.operation, '--subject', str(args.subject)]
    print(f'Home Access {args.operation} on inventory control host {host}; subject {args.subject}.', flush=True)
    if args.operation in ('bootstrap-operator', 'recover-operator'):
        print('After the username, choose E to enter a password or G to display a generated one. Use a private, unrecorded terminal.', flush=True)
    else:
        print('Enter the Home Access username, then its NEW password twice (16+ characters).', flush=True)
    print('This is not the secrets-bundle or SSH password. Escape cancels password entry.', flush=True)
    raise SystemExit(subprocess.call(ssh+[shlex.join(remote)]))


if __name__ == '__main__':
    main()
