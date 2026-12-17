#!/usr/bin/env python3
"""Create an independently versioned operator repository from an installed recipe.

No infrastructure, credentials, remotes or commits are created. Existing paths are
never replaced. Recipe content must match the installed distribution manifest.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
import uuid

FORBIDDEN = {'.git', '.local', '.operations', '__pycache__'}
IGNORE = '''# Local operations, credentials and generated state
/.operations/
/.local/
.env
.env.*
!.env.example
!.env.sample
.ssh/
.kube/
*.kubeconfig
kubeconfig
kubeconfig.*
*.secrets.json
*.secrets.age
*.age
.secrets/
secrets/
credentials/
credentials.json
credentials.yaml
credentials.yml
*age-key.txt
agent-secret
join-token
server-token
*.pem
*.key
*.p12
*.pfx
id_ed25519*
id_rsa*
vault-password*
*.iso
*.img
*.vhdx
*.avhdx
*.qcow2
autoinstall*.yaml
nail-soup-wifi.json
__pycache__/
*.pyc
.venv/
**/bin/
**/obj/
*.retry
.terraform/
*.tfstate*
*.tfvars*
*.tfplan
'''


def manifest_files(recipe):
    origin = json.loads((recipe / 'recipe-manifest.json').read_text(encoding='utf-8'))
    if origin.get('schema') != 1 or not isinstance(origin.get('files'), dict) or not origin['files']:
        raise ValueError('Expected an installed, content-identified recipe.')
    canonical = json.dumps(origin['files'], sort_keys=True, separators=(',', ':')).encode()
    if hashlib.sha256(canonical).hexdigest() != origin.get('recipeSha256'):
        raise ValueError('Recipe manifest content identity does not match.')
    selected = []
    for relative, metadata in origin['files'].items():
        path = PurePosixPath(relative)
        if path.is_absolute() or '\\' in relative or ':' in relative or not path.parts or any(p in FORBIDDEN or p in ('..', '.') for p in path.parts):
            raise ValueError('Unsafe recipe path.')
        file = recipe.joinpath(*path.parts)
        if any(part.is_symlink() for part in [file, *file.parents] if part != recipe.parent):
            raise ValueError('Recipe symlink/reparse paths are not supported.')
        if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != metadata['sha256']:
            raise ValueError(f'Recipe file changed or is missing: {relative}')
        selected.append((relative, file, metadata))
    return origin, selected


def create_site(recipe, destination, site_name, domain):
    if not re.fullmatch(r'[a-z][a-z0-9-]{1,62}', site_name):
        raise ValueError('Use a lowercase site name with letters, digits and hyphens.')
    if len(domain) > 253 or not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}', domain):
        raise ValueError('Provide an explicit lowercase application domain, such as apps.example.home.arpa.')
    recipe = recipe.resolve(strict=True)
    destination = destination.absolute()
    if destination.exists() or destination.is_symlink():
        raise ValueError('Destination already exists; no operator files were changed.')
    if recipe.parent == destination.resolve() or recipe.parent in destination.resolve().parents:
        raise ValueError('The operator repository must be outside the installed recipe.')
    if not destination.parent.is_dir():
        raise ValueError('Create the intended parent directory first.')
    origin, files = manifest_files(recipe)
    identity = dict(schema=1, siteName=site_name, credentialNamespace=uuid.uuid4().hex)
    reserved = {'README.md', 'SITE.md', 'CHECKLIST.md', '.recipe-origin.json', '.gitignore', 'site-identity.json'}
    if any(name in reserved for name, _, _ in files):
        raise ValueError('Recipe collides with generated operator-repository files.')
    with tempfile.TemporaryDirectory(prefix='.new-site-', dir=destination.parent) as folder:
        staging = Path(folder) / 'repository'
        staging.mkdir(mode=0o700)
        for relative, source, metadata in files:
            target = staging / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            # Read and recheck the same bytes actually copied, not an earlier hash.
            content = source.read_bytes()
            if hashlib.sha256(content).hexdigest() != metadata['sha256']:
                raise ValueError('Recipe changed during repository creation.')
            target.write_bytes(content)
            target.chmod(0o755 if metadata['executable'] else 0o644)
        (staging / '.recipe-origin.json').write_text(json.dumps(origin, sort_keys=True, indent=2)+'\n', encoding='utf-8')
        (staging / 'site-identity.json').write_text(json.dumps(identity, indent=2)+'\n', encoding='utf-8')
        (staging / '.gitignore').write_text(IGNORE, encoding='utf-8')
        (staging / 'README.md').write_text(f'''# {site_name}

Operator-owned infrastructure source, application code, configuration and runbooks.
Application domain: `{domain}`. Start with the [deployment checklist](CHECKLIST.md), [site choices](SITE.md),
[bootstrap](bootstrap/README.md) and [operating guidance](AGENTS.md).

The upstream recipe content identity is recorded in `.recipe-origin.json`.
Run provisioning and operating commands from this repository. Installed skill
updates do not replace this source or its site configuration. Review upstream
changes against the recorded baseline and merge them deliberately.

Keep site-specific non-secret configuration in its owning versioned files.
Keep local change history under ignored `.operations/`, transient controller state
under ignored `.local/`, and secrets/recovery exports in protected external stores.
No cluster has been provisioned and no remote or commit has been created.
''', encoding='utf-8')
        (staging / 'CHECKLIST.md').write_text(f'''# {site_name} deployment checklist

Record scope and operator decisions before starting. Update after every
milestone and reopen this file when resuming. Add a row per selected service,
integration and additional operator request from [installation verification](docs/installation-verification.md).
Record the original profile and its outcomes before starting. Compare them with
these rows on resume and at handover. Record optional items outside the original
scope separately. Backup and vault exceptions never exclude history or reviews.
Split combined checks when results differ. Keep subsequent scope changes visible.

Mark [x] only with dated evidence and a result. For an exception leave [ ]
and record EXCEPTION, explicit operator approval and date, impact, owner and
revisit condition. Pending, failed or blocked items prevent handover as done.
Never silently drop a row. Record no secrets or signed URLs.

- [ ] Site identity, inventory, pinned access, independent recovery and authorized targets
- [ ] Media, disk selection, installation and discovered hardware roles
- [ ] Node readiness, service DNS, volume persistence and reboot
- [ ] Selected services independently redeployed and checked after restart
- [ ] Home Access password login and recovery
- [ ] Nexus SSO and exact subject authorization
- [ ] Grafana SSO, expected role and dashboard
- [ ] Headlamp SSO and permitted Kubernetes operation
- [ ] Trusted client URLs, actual sign-in, permissions and anonymous denial per service
- [ ] Nexus topology, links, visible failures and selected optional checks reconciled
- [ ] Grafana in Nexus, real panel data after sign-in and refresh
- [ ] Real logs, current metrics and trace received
- [ ] Selected hardware and local inference verified under load
- [ ] Home platform health history advances across collection intervals and survives Nexus replacement
- [ ] Private AI scheduled Operations review has a new report ID, matching evidence and signed-in Nexus text
- [ ] After host reboot, client access and selected services recover without manual restart
- [ ] Datastore, matching token, selected data and controller restore tested
- [ ] Site adaptations recorded, temporary access closed and closure verified
- [ ] Final review of every row with evidence or approved exceptions, links and recovery instructions
''', encoding='utf-8')
        (staging / 'SITE.md').write_text(f'''# {site_name}: site choices

- Application domain: `{domain}`
- Preserve the tracked `site-identity.json` for controller handoff and recovery.
  Initialize a separate repository for each new cluster.
- Installation: new; assess hardware and approve exact targets before provisioning.
- Controller: establish independent access and protected local state.
- Hosts/roles, IP ranges and SSH pins: collect and record after verified enrollment.
- Administrator, trust custody, selected services and recovery destination: establish
  explicit site-owned inputs before deployment.

This document records choices; it is not a global runtime configuration file.
Pass actual inputs through each owning script/playbook and inspect the resolved
targets. Sample/default settings are not evidence of this site's identity.
''', encoding='utf-8')
        subprocess.run(['git', '-c', 'init.templateDir=', 'init', '--initial-branch=main', str(staging)],
                       capture_output=True, check=True)
        subprocess.run(['git', '-C', str(staging), 'add', '--force', '--', 'site-identity.json'],
                       capture_output=True, check=True)
        # Atomically reserve the destination; POSIX rename alone can replace an
        # existing empty directory. Retain an incomplete new tree after failure.
        destination.mkdir(mode=0o700)
        marker = destination / '.site-creation-incomplete'
        marker.write_text('Creation in progress; inspect before retrying.\n', encoding='utf-8')
        for child in staging.iterdir():
            target = destination / child.name
            if target.exists() or target.is_symlink():
                raise ValueError('Unexpected file in newly reserved destination; nothing replaced.')
            child.rename(target)
        marker.unlink()
    return origin['recipeSha256']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--destination', required=True, type=Path)
    parser.add_argument('--site-name', required=True)
    parser.add_argument('--domain', required=True, help='Explicit application DNS suffix')
    args = parser.parse_args()
    os.umask(0o077)
    digest = create_site(Path(__file__).resolve().parents[2], args.destination, args.site_name, args.domain)
    print(f'Created operator repository: {args.destination.resolve()}')
    print(f'Upstream recipe SHA-256: {digest}')
    print('No host, cluster, remote, commit or credential was created.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        raise SystemExit(f'Site initialization failed: {error}') from None
