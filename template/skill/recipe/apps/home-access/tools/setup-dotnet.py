"""Install the checksum-pinned development SDK locally; never changes system .NET."""
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import tarfile
import tempfile
import urllib.request
import zipfile

APP = Path(__file__).resolve().parents[1]


def main():
    manifest = json.loads((APP/'tools/dotnet-sdk.json').read_text())
    system = {'Windows': 'win', 'Linux': 'linux', 'Darwin': 'osx'}.get(platform.system())
    arch = {'AMD64': 'x64', 'x86_64': 'x64', 'aarch64': 'arm64', 'arm64': 'arm64'}.get(platform.machine())
    artifact = next((x for x in manifest['artifacts'] if x['rid'] == f'{system}-{arch}'), None)
    if not artifact:
        raise SystemExit('No reviewed SDK artifact for this platform. Add its official URL/hash before installation.')
    destination = APP/'.local/dotnet'/manifest['version']
    executable = destination/('dotnet.exe' if system == 'win' else 'dotnet')
    marker = destination/'.installing'
    if executable.exists() and not marker.exists():
        subprocess.run([str(executable), '--version'], cwd=APP, check=True)
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='sdk-', dir=destination.parent) as temp:
        archive = Path(temp)/'sdk.archive'
        print('Downloading the reviewed .NET SDK into app-local state.', flush=True)
        with urllib.request.urlopen(artifact['url'], timeout=120) as response, archive.open('wb') as output:
            while block := response.read(1024*1024):
                output.write(block)
        with archive.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha512').hexdigest() != artifact['sha512']:
                raise SystemExit('SDK checksum mismatch; nothing installed.')
        destination.mkdir(exist_ok=True)
        marker.write_text('Installation incomplete; rerun the verified installer before use.')
        unpacked = destination
        if artifact['url'].endswith('.zip'):
            with zipfile.ZipFile(archive) as source:
                for name in source.namelist():
                    if not (unpacked/name).resolve().is_relative_to(unpacked.resolve()):
                        raise SystemExit('Unsafe SDK archive path.')
                source.extractall(unpacked)
        else:
            with tarfile.open(archive, 'r:gz') as source:
                source.extractall(unpacked, filter='data')
        marker.unlink()
    subprocess.run([str(executable), '--version'], cwd=APP, check=True)
    print('Local SDK installed. Run tools/check.py; system runtimes were not modified.')


if __name__ == '__main__':
    main()
