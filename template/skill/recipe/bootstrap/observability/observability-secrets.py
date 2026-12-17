"""Create missing local Grafana credentials; preserve existing values and store mode."""
import argparse
import json
from pathlib import Path
import secrets
import os
import tempfile

ROOT=Path(__file__).resolve().parents[2]


def ensure(path):
    path=Path(path)
    if path.is_symlink():raise ValueError('Credential destination must not be a symlink')
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    values=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    if not isinstance(values,dict):raise ValueError('Expected a credential object')
    fields=('admin_password','operator_password','secret_key')
    if path.exists() and all(key in values for key in fields):
        os.chmod(path,0o600);return
    for key in fields:values.setdefault(key,secrets.token_urlsafe(36))
    temporary=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as output:
            temporary=Path(output.name);json.dump(values,output,indent=2);output.write('\n')
        os.chmod(temporary,0o600);os.replace(temporary,path);temporary=None
    finally:
        if temporary is not None:temporary.unlink(missing_ok=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--path',type=Path,default=ROOT/'.local/observability/credentials.json')
    args=parser.parse_args();os.umask(0o077)
    ensure(args.path)
    print('Grafana credential records ready; existing values preserved.')
