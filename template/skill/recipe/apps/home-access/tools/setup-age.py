"""Install the checksum-pinned official age CLI in app-local controller state; no system changes."""
import hashlib
import io
import json
from pathlib import Path
import platform
import tarfile
import urllib.request
import zipfile
from vault_portable import private_new

APP = Path(__file__).resolve().parents[1]


def main():
    pin = json.loads((APP / 'tools/age.json').read_text())
    system = platform.system().lower()
    machine = {'x86_64': 'amd64', 'amd64': 'amd64', 'aarch64': 'arm64', 'arm64': 'arm64'}.get(platform.machine().lower())
    target = system + '-' + str(machine)
    if target not in pin['sha256']:
        raise SystemExit('This controller architecture has no reviewed age artifact.')
    suffix = '.zip' if system == 'windows' else '.tar.gz'
    url = 'https://github.com/FiloSottile/age/releases/download/v%s/age-v%s-%s%s' % (pin['version'], pin['version'], target, suffix)
    with urllib.request.urlopen(url, timeout=60) as response:
        archive = response.read(40 * 1024 * 1024 + 1)
    if len(archive) > 40 * 1024 * 1024 or hashlib.sha256(archive).hexdigest() != pin['sha256'][target]:
        raise SystemExit('age download did not match the reviewed release checksum; nothing installed.')
    name = 'age.exe' if system == 'windows' else 'age'
    member = 'age/' + name
    if system == 'windows':
        with zipfile.ZipFile(io.BytesIO(archive)) as package:
            item = package.getinfo(member)
            if item.file_size > 32 * 1024 * 1024:
                raise SystemExit('Unexpected age binary size.')
            binary = package.read(item)
    else:
        with tarfile.open(fileobj=io.BytesIO(archive), mode='r:gz') as package:
            item = package.getmember(member)
            if not item.isfile() or item.size > 32 * 1024 * 1024:
                raise SystemExit('Unexpected age binary member.')
            binary = package.extractfile(item).read()
    destination = APP / '.local/age' / pin['version'] / target
    destination.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = destination / name
    if path.exists():
        if path.read_bytes() != binary:
            raise SystemExit('An existing local executable differs; inspect it before replacement.')
    else:
        private_new(path, binary)
    path.chmod(0o755)
    print('Reviewed age %s installed locally for %s. System age was not changed.' % (pin['version'], target))


if __name__ == '__main__':
    main()
