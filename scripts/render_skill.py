#!/usr/bin/env python3
"""Render distribution instructions without rewriting bundled recipe assets."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil


def render(repo: Path, output: Path) -> Path:
    values = {}
    for line in (repo / 'config/defaults.env').read_text(encoding='utf-8').splitlines():
        if line.strip() and not line.lstrip().startswith('#'):
            key, value = line.split('=', 1)
            values[key.strip()] = value.strip().strip('"')
    for key in ('PRODUCT_NAME', 'PRODUCT_TITLE', 'PRODUCT_VERSION'):
        values[key] = os.environ.get(key) or values[key]
    if not re.fullmatch(r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-[0-9A-Za-z][0-9A-Za-z.-]*)?(?:\+[0-9A-Za-z][0-9A-Za-z.-]*)?',values['PRODUCT_VERSION']):
        raise ValueError('PRODUCT_VERSION must be a semantic version, optionally with a prerelease/build suffix')
    name = values['PRODUCT_NAME']
    if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', name) or len(name) > 64:
        raise ValueError('PRODUCT_NAME must be a skill name, not a path')
    source = repo / 'template/skill'
    destination = output / name
    if destination.exists():
        raise ValueError('Render into a fresh output directory to avoid stale files')
    if source.resolve() in destination.resolve().parents:
        raise ValueError('Output must be outside the skill template')
    shutil.copytree(source, destination, symlinks=True, ignore=shutil.ignore_patterns('.git', '.local', '.operations', '__pycache__', '*.pyc', 'bin', 'obj', '.build', '.venv'))
    for path in destination.rglob('*'):
        if path.is_symlink():
            raise ValueError('Skill symlinks are not supported')
        if not path.is_file() or 'recipe' in path.relative_to(destination).parts:
            continue
        if path.suffix not in ('.md', '.yaml', '.yml'):
            continue
        content = path.read_text(encoding='utf-8')
        for key in ('PRODUCT_NAME', 'PRODUCT_TITLE', 'PRODUCT_VERSION'):
            content = content.replace('__' + key + '__', values[key])
        if re.search(r'__PRODUCT_[A-Z_]+__', content):
            raise ValueError(f'Unresolved distribution placeholder: {path}')
        path.write_text(content, encoding='utf-8', newline='\n')
    recipe = destination / 'recipe'
    shutil.copyfile(repo / 'LICENSE', recipe / 'LICENSE')
    files = {}
    for path in sorted(recipe.rglob('*')):
        if path.is_symlink():
            raise ValueError('Recipe symlinks are not supported')
        if path.is_file():
            relative = path.relative_to(recipe).as_posix()
            if any(part in ('.git', '.local', '.operations', '__pycache__') for part in path.relative_to(recipe).parts):
                raise ValueError('Recipe contains local/runtime state')
            files[relative] = {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                               'executable': path.suffix == '.sh'}
    canonical = json.dumps(files, sort_keys=True, separators=(',', ':')).encode()
    manifest = {'schema': 1, 'product': name, 'recipeSha256': hashlib.sha256(canonical).hexdigest(), 'files': files}
    (recipe / 'recipe-manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True)+'\n', encoding='utf-8')
    installed = {path.relative_to(destination).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                 for path in sorted(destination.rglob('*')) if path.is_file()}
    installation = hashlib.sha256(json.dumps(installed,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    launch = {'schema':1,'product':name,'title':values['PRODUCT_TITLE'],'version':values['PRODUCT_VERSION'],
              'recipeSha256':manifest['recipeSha256'],'installationSha256':installation}
    (destination/'launch.json').write_text(json.dumps(launch,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    return destination


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo-root', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    print(render(args.repo_root.resolve(), args.output_dir.resolve()))
