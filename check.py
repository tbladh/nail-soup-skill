"""Verify distribution tests and recipe syntax without accessing a configured site."""
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
RECIPE_CHECK = ROOT / 'template/skill/recipe/bootstrap/check.py'


def main():
    subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v'],
                   cwd=ROOT, check=True)
    if os.name == 'nt':
        path = subprocess.check_output(['wsl.exe', '--exec', 'wslpath', '-a', str(RECIPE_CHECK)],
                                       text=True).strip()
        command = ['wsl.exe', '--exec', 'python3', path]
    else:
        command = [sys.executable, str(RECIPE_CHECK)]
    subprocess.run(command, cwd=ROOT, check=True)


if __name__ == '__main__':
    main()
