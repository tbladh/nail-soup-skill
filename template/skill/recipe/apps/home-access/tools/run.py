"""Run the built local application or an interactive controller command with its patched runtime."""
import json
import os
from pathlib import Path
import subprocess
import sys

APP = Path(__file__).resolve().parents[1]
manifest = json.loads((APP/'tools/dotnet-sdk.json').read_text())
local = APP/'.local/dotnet'/manifest['version']
dotnet = local/('dotnet.exe' if os.name == 'nt' else 'dotnet')
application = APP/'src/HomeAccess/bin/Debug/net10.0/HomeAccess.dll'
if not dotnet.exists() or (local/'.installing').exists():
    raise SystemExit('Install the reviewed SDK with tools/setup-dotnet.py first.')
if not application.exists():
    raise SystemExit('Run tools/check.py to build and verify the application first.')
raise SystemExit(subprocess.run([str(dotnet), str(application), *sys.argv[1:]], cwd=APP/'src/HomeAccess',
    env=dict(os.environ, DOTNET_ROOT=str(local), PATH=str(local)+os.pathsep+os.environ.get('PATH', ''))).returncode)
