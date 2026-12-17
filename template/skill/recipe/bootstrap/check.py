"""Check bootstrap source and playbook syntax without accessing a live cluster.

Run under Linux/WSL with Python3, PyYAML and Ansible installed. Uses a temporary
synthetic inventory; --syntax-check never executes provisioning tasks. Fails on
Python/shell syntax, stale repository bootstrap references or playbook syntax.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import ast
import json
import re
import subprocess
import tempfile
import yaml

ROOT = Path(__file__).resolve().parents[1]


def main():
    errors = []
    for path in (ROOT / 'bootstrap').rglob('*.py'):
        ast.parse(path.read_text(encoding='utf-8-sig'), filename=str(path))
    for path in (ROOT / 'bootstrap').rglob('*.sh'):
        subprocess.run(['bash', '-n'], input=path.read_bytes().replace(b'\r\n', b'\n'), check=True)
    excluded = {'.git', '.local', '.operations', 'obj', 'bin', '__pycache__'}
    sources = {path for path in ROOT.rglob('*') if not excluded.intersection(path.relative_to(ROOT).parts)}
    for path in sorted(sources):
        if not path.is_file() or path.suffix not in ('.md', '.py', '.yml', '.j2', '.json', '.ps1'):
            continue
        for match in re.finditer(r'(?<![\w/.-])bootstrap/[\w./-]+', path.read_text(encoding='utf-8-sig')):
            ref = match.group().rstrip('.')
            if Path(ref).suffix in ('.md', '.py', '.yml', '.yaml', '.j2', '.json', '.ps1', '.sh', '.conf', '.apparmor') and not (ROOT / ref).exists():
                errors.append(f'{path.relative_to(ROOT)}: missing {ref}')
    playbooks = []
    for path in sorted(set((ROOT / 'bootstrap').rglob('*.yml')) | set((ROOT / 'apps').glob('*/deploy/*.yml'))):
        text = path.read_text(encoding='utf-8-sig')
        data = yaml.safe_load(text)
        dependencies = []
        def visit(value):
            if isinstance(value, list):
                for item in value: visit(item)
            elif isinstance(value, dict):
                for key, item in value.items():
                    short = key.rsplit('.', 1)[-1]
                    if short in ('import_playbook', 'import_tasks', 'include_tasks', 'script') and isinstance(item, str):
                        dependencies.append(item.split()[0])
                    if short in ('copy', 'template') and isinstance(item, dict) and not item.get('remote_src'):
                        if isinstance(item.get('src'), str): dependencies.append(item['src'])
                    if short == 'vars_files' and isinstance(item, list): dependencies.extend(x for x in item if isinstance(x, str))
                    if short == 'include_vars' and isinstance(item, dict) and isinstance(item.get('file'), str): dependencies.append(item['file'])
                    visit(item)
        visit(data)
        for match in re.finditer(r"lookup\(['\"](?:ansible\.builtin\.)?(?:file|template)['\"]\s*,\s*['\"]([^'\"]+)", text):
            dependencies.append(match.group(1))
        for dependency in dependencies:
            if path.is_relative_to(ROOT / 'bootstrap'):
                dependency = dependency.replace('{{ playbook_dir }}', str(path.parent))
            target = path.parent / dependency
            if '{{' not in dependency and (not target.is_absolute() or target.is_relative_to(ROOT)) and not target.exists():
                errors.append(f'{path.relative_to(ROOT)}: missing local dependency {dependency}')
        if isinstance(data, list) and any(isinstance(item, dict) and ('hosts' in item or 'import_playbook' in item) for item in data):
            playbooks.append(path)
    with tempfile.TemporaryDirectory(prefix='nail-soup-check-') as folder:
        inventory = Path(folder) / 'inventory.json'
        inventory.write_text(json.dumps({'all': {'children': {name: {'hosts': {host: {'ansible_connection': 'local', 'node_ipv4': ip}}} for name, host, ip in [('control', 'check-control', '192.0.2.10'), ('workers', 'check-worker', '192.0.2.11'), ('dns_secondary', 'check-dns', '192.0.2.12')]}}}))
        def syntax(path):
            result = subprocess.run(['ansible-playbook', '-i', str(inventory), str(path), '--syntax-check', '-e', 'maintenance_targets=control'], cwd=ROOT, capture_output=True, text=True)
            if result.returncode:
                return str(path.relative_to(ROOT)) + ':\n' + result.stdout + result.stderr
        with ThreadPoolExecutor(max_workers=4) as pool:
            errors.extend(error for error in pool.map(syntax, playbooks) if error)
    if errors:
        raise SystemExit('\n'.join(errors))
    example = ROOT / 'config/ai-gateway.example.json'
    if example.is_file():
        value = json.loads(example.read_text(encoding='utf-8'))
        if not isinstance(value.get('ai_backends'), list) or not isinstance(value.get('ai_backend_cidrs'), list):
            raise SystemExit('AI gateway example must contain backend and CIDR lists.')
        if not (ROOT / 'config/ai-gateway.json').is_file():
            print('Optional AI gateway has no site configuration. Syntax checked with no deployment.')
    print(f'Bootstrap checks passed: Python/shell syntax, repository references and {len(playbooks)} playbooks. No live changes.')


if __name__ == '__main__':
    main()
