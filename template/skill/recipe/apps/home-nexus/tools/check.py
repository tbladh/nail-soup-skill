"""Run local Nexus checks without credentials, cluster access or deployment."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

APP = Path(__file__).resolve().parents[1]


def run(argv, **kwargs):
    subprocess.run(argv, cwd=APP, check=True, **kwargs)


def main():
    if not shutil.which('node'):
        raise SystemExit('Install Node.js for the browser checks; no package install is required.')
    if sys.platform == 'win32':
        # review.py uses Linux fcntl. WSL executes tests only; it needs no controller.
        if not shutil.which('wsl'):
            raise SystemExit('Linux or WSL with Python 3 is required for Nexus backend tests.')
        linux_app = subprocess.check_output(['wsl', '--exec', 'wslpath', '-a', str(APP)], text=True).strip()
        run(['wsl', '--exec', 'env', 'PYTHONPATH='+linux_app+'/src',
             'python3', '-B', '-m', 'unittest', 'discover', '-s', linux_app+'/tests', '-p', 'test_*.py'])
    else:
        env = dict(os.environ, PYTHONPATH=str(APP/'src'))
        run([sys.executable, '-B', '-m', 'unittest', 'discover', '-s', 'tests', '-p', 'test_*.py'], env=env)
    run(['node', '--check', 'web/status.js'])
    run(['node', '--test', 'tests/test_ui.cjs'])
    output = subprocess.check_output([sys.executable, '-B', str(APP/'tools/build-content.py')], cwd=APP, text=True)
    snapshot = json.loads(output)
    files = json.loads(snapshot['configs.json'])['files']
    paths = {item['path'] for item in files}
    missing = [item['config'] for item in json.loads(snapshot['catalog.json']) if item['config'] not in paths]
    if missing:
        raise SystemExit('Catalogue references unpublished source files: '+str(missing))
    print('Public source snapshot built:', len(files), 'allowlisted files. No live checks or deployments performed.')


if __name__ == '__main__':
    main()
