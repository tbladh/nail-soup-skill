"""Build a pinned OCI archive without Docker or a registry push; no credentials included."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile

APP = Path(__file__).resolve().parents[1]
ROOT = APP.parents[1]


def main():
    if subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=normal'], cwd=ROOT, text=True).strip():
        raise SystemExit('Commit/review the source checkpoint before producing an immutable release archive.')
    source = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    sdk = json.loads((APP/'tools/dotnet-sdk.json').read_text())
    local = APP/'.local/dotnet'/sdk['version']
    dotnet = local/('dotnet.exe' if os.name == 'nt' else 'dotnet')
    pin = json.loads((APP/'tools/container.json').read_text())
    output = APP/'.local/releases'/source
    output.mkdir(parents=True, exist_ok=True)
    archive = output/'home-access.tar.gz'
    env = dict(os.environ, DOTNET_ROOT=str(local), DOTNET_CLI_TELEMETRY_OPTOUT='1')
    subprocess.run([str(dotnet), 'publish', 'src/HomeAccess', '-c', 'Release', '-r', pin['runtimeIdentifier'],
        '--self-contained', 'false', '/t:PublishContainer', '-p:RestoreLockedMode=true',
        '-p:ContainerBaseImage='+pin['baseImage'], '-p:ContainerUser='+pin['user'],
        '-p:ContainerRepository=home-access', '-p:ContainerImageTags='+source[:12],
        '-p:ContainerArchiveOutputPath='+str(archive)], cwd=APP, env=env, check=True)
    with archive.open('rb') as stream:
        checksum = hashlib.file_digest(stream, 'sha256').hexdigest()
    with tarfile.open(archive, 'r:*') as data:
        members = data.getnames()
        # SDK archives contain an OCI index or a Docker manifest, depending on SDK.
        if 'index.json' in members:
            index = json.load(data.extractfile('index.json'))
            digest = index['manifests'][0]['digest']
        else:
            digest = None
    (output/'release.json').write_text(json.dumps({'sourceCommit': source, 'archive': str(archive),
        'sha256': checksum, 'imageTag': 'home-access:'+source[:12], 'manifestDigest': digest,
        'baseImage': pin['baseImage']}, indent=2)+'\n')
    print('Release archive and integrity manifest ready under ignored app-local state.')


if __name__ == '__main__':
    main()
