"""Build and check local identity and disabled-mode exposure; no secrets or cluster access needed."""
from pathlib import Path
import json
import os
import argparse
import subprocess
import sys

APP = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit', action='store_true', help='Query current NuGet advisories; requires network access.')
    args = parser.parse_args()
    manifest = json.loads((APP/'tools/dotnet-sdk.json').read_text())
    local = APP/'.local/dotnet'/manifest['version']
    dotnet = local/('dotnet.exe' if os.name == 'nt' else 'dotnet')
    if not dotnet.exists() or (local/'.installing').exists():
        raise SystemExit('Run python tools/setup-dotnet.py to install the reviewed patched SDK locally.')
    env = dict(os.environ, DOTNET_ROOT=str(local), PATH=str(local)+os.pathsep+os.environ.get('PATH', ''))
    for argv in [
        ['dotnet', 'restore', 'HomeAccess.slnx', '--locked-mode'],
        ['dotnet', 'build', 'HomeAccess.slnx', '--no-restore'],
        [sys.executable, '-B', 'tools/dependency-inventory.py'],
        ['dotnet', 'test', 'HomeAccess.slnx', '--no-build', '--verbosity', 'quiet'],
        [sys.executable, '-B', '-m', 'unittest', 'discover', '-s', 'tests', '-p', 'test_*.py'],
    ]:
        if argv[0] == 'dotnet':
            argv[0] = str(dotnet)
        subprocess.run(argv, cwd=APP, check=True, env=env)
    subprocess.run(['node', '--check', 'src/HomeAccess/wwwroot/assets/account.js'], cwd=APP, check=True)
    for asset in ('password-tools.js', 'vault.js'):
        subprocess.run(['node', '--check', 'src/HomeAccess/wwwroot/assets/'+asset], cwd=APP, check=True)
    subprocess.run(['node', '--test', 'tests/test_password_tools.cjs'], cwd=APP, check=True)
    if args.audit:
        result = json.loads(subprocess.check_output([str(dotnet), 'list', 'HomeAccess.slnx', 'package',
            '--vulnerable', '--include-transitive', '--format', 'json'], cwd=APP, env=env, text=True))
        affected = [package['id'] for project in result.get('projects', []) for framework in project.get('frameworks', [])
            for kind in ['topLevelPackages', 'transitivePackages'] for package in framework.get(kind, []) if package.get('vulnerabilities')]
        if affected:
            raise SystemExit('NuGet advisories require review: '+', '.join(sorted(set(affected))))
        print('Current NuGet advisory query returned no affected resolved packages; runtime/OS review remains separate.')


if __name__ == '__main__':
    main()
