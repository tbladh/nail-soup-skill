"""Check or regenerate the resolved package/licence inventory from locked packages."""
import argparse
import json
import os
from pathlib import Path
import xml.etree.ElementTree as ET

APP = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    cache = Path(os.environ.get('NUGET_PACKAGES', Path.home()/'.nuget/packages'))
    packages = {}
    overrides = json.loads((APP/'tools/licence-overrides.json').read_text())
    for lock in [APP/'src/HomeAccess/packages.lock.json', APP/'tests/HomeAccess.Tests/packages.lock.json',
                 APP/'tools/HomeAccess.Design/packages.lock.json']:
        for framework in json.loads(lock.read_text())['dependencies'].values():
            for name, metadata in framework.items():
                version = metadata.get('resolved')
                if not version:
                    continue
                nuspec = cache/name.lower()/version.lower()/(name.lower()+'.nuspec')
                if not nuspec.exists():
                    raise SystemExit('Restore locked dependencies before checking licence metadata: '+name)
                root = ET.parse(nuspec).getroot()
                licence = next((e for e in root.iter() if e.tag.split('}')[-1] == 'license'), None)
                if licence is None:
                    reviewed = overrides.get(name.lower()+'/'+version)
                    if not reviewed:
                        raise SystemExit('Package licence needs explicit review: '+name)
                    packages[(name.lower(), version)] = {'package': name, 'version': version, **reviewed}
                else:
                    packages[(name.lower(), version)] = {'package': name, 'version': version,
                        'licenceKind': licence.get('type'), 'licence': licence.text}
    inventory = {'schema': 1, 'packages': [packages[key] for key in sorted(packages)]}
    target = APP/'dependency-inventory.json'
    if args.write:
        target.write_text(json.dumps(inventory, indent=2)+'\n')
    elif not target.exists() or json.loads(target.read_text()) != inventory:
        raise SystemExit('Dependency inventory differs; review licence changes and regenerate with --write.')
    print('Resolved dependency licence inventory checked:', len(packages), 'packages.')


if __name__ == '__main__':
    main()
