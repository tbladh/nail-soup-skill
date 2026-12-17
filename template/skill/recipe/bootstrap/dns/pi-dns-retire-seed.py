"""Run as root on the enrolled Pi after independently verifying permanent SSH."""
from pathlib import Path
from pwd import getpwnam
import subprocess
import tempfile
import json


def main():
    permanent = Path('/etc/ssh/ssh_host_ed25519_permanent_key')
    assert permanent.is_file(), 'Permanent host identity missing'
    effective = subprocess.check_output(['/usr/sbin/sshd', '-T'], text=True)
    assert 'hostkey '+str(permanent)+'\n' in effective
    assert (Path(getpwnam('infra-automation').pw_dir) / '.ssh/authorized_keys').stat().st_size
    # Keep instance-id, per-instance semaphores, Wi-Fi seed and Netplan intact.
    # Re-detection of the same NoCloud instance does not rerun enrollment modules.
    hostname = subprocess.check_output(['hostname'], text=True).strip()
    safe = '#cloud-config\nhostname: '+json.dumps(hostname)+'\nusers: []\nssh_pwauth: false\nssh_deletekeys: false\nssh_genkeytypes: [ed25519]\n'
    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml') as candidate:
        candidate.write(safe)
        candidate.flush()
        subprocess.run(['cloud-init', 'schema', '--config-file', candidate.name], check=True, capture_output=True)
    seed = Path('/boot/firmware/user-data')
    assert seed.is_file(), 'Expected Pi boot seed missing'
    seed.write_text(safe)
    count = 1
    for instance in Path('/var/lib/cloud/instances').iterdir():
        if not instance.is_dir(): continue
        for name in ('user-data.txt', 'cloud-config.txt'):
            path = instance/name
            if path.exists(): path.write_text(safe); count += 1
        # Derived MIME and pickled datasource cache contain copies of the old key.
        # Cloud-init reconstructs these from the sanitized seed, retaining semaphores.
        for name in ('user-data.txt.i', 'obj.pkl'):
            (instance/name).unlink(missing_ok=True)
    for path in Path('/etc/sudoers.d').iterdir():
        if path.is_file() and 'pi-bootstrap' in path.read_text():
            path.write_text(''.join(line for line in path.read_text().splitlines(True) if 'pi-bootstrap' not in line))
    subprocess.run(['/usr/sbin/visudo', '-c'], check=True, stdout=subprocess.DEVNULL)
    print(f'Retired bootstrap seed/cache; {count} sanitized records; Wi-Fi and instance state preserved.')


if __name__ == '__main__': main()
