"""Prepare an optimistic catalogue-only patch, preserving deployed app code/assets."""
import datetime as dt
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'apps/home-nexus/src'))
from catalog import catalog

SELECTED = ('apps/home-nexus/src/catalog.py', 'config/wikipedia-app.json',
            'bootstrap/storage/wikipedia-volume.yml')


def build(existing, selected=SELECTED):
    spec = importlib.util.spec_from_file_location('content', Path(__file__).with_name('build-content.py'))
    content = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(content)
    configs = json.loads(existing['data']['configs.json'])
    files = configs['files']
    for name in dict.fromkeys(selected):
        if name not in content.FILES:
            raise ValueError('Selected source is not in the reviewed source allowlist')
        path = ROOT / name
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError('Selected source must stay inside the repository')
        text = path.read_text(encoding='utf-8')
        if 'PRIVATE KEY-----' in text:
            raise ValueError('Private key marker in selected source')
        entry = {'path': name, 'description': content.FILES[name], 'content': text,
                 'sha256': hashlib.sha256(text.encode()).hexdigest(), 'kind': 'Repository source template'}
        index = next((i for i, old in enumerate(files) if old['path'] == name), None)
        if index is None:
            files.append(entry)
        else:
            files[index] = entry
    configs['builtAt'] = dt.datetime.now(dt.timezone.utc).isoformat()
    configs['sourceDigest'] = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
    return [
        {'op': 'test', 'path': '/metadata/resourceVersion', 'value': existing['metadata']['resourceVersion']},
        {'op': 'replace', 'path': '/data/catalog.json', 'value': json.dumps(catalog())},
        {'op': 'replace', 'path': '/data/configs.json', 'value': json.dumps(configs)},
    ]


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--include-source', action='append', default=[])
    args = parser.parse_args()
    print(json.dumps(build(json.load(sys.stdin), (*SELECTED, *args.include_source))))
