# Controller credentials and recovery

Manage protected credential references and encrypted recovery exports. These tools can read secrets: use the documented protected terminal workflow and never capture secret output.

Follow [the owning runbook](../../docs/operations.md) for prerequisites, inputs, retry
behaviour, verification and recovery. Commands run from the repository root; choose
the intended inventory explicitly. [Bootstrap index](../README.md).

## Cluster identity

Each new operator repository tracks a non-secret `site-identity.json` in Git.
The initializer generates a random ID once and stages that file for the first
commit. Preserve it across controller handoffs, moves, recovery and upgrades.
Initialize a fresh repository for another cluster, even with the same name.
Run credential helpers from the selected site's checkout. Restore a missing
or altered identity from trusted site history before accessing credentials.

The prefix `nail-soup/<credentialNamespace>/` separates controller and service
entries in Windows Credential Manager (also through WSL), macOS Keychain and
Linux Secret Service where supported. The ID is public configuration. Keep the
store protected independently. New sites never search unprefixed credentials.
An older site requires deliberate identity assignment and credential migration.
Only a pre-existing, independently managed installation may explicitly retain
legacy controller entries. Preserve the previous recovery route through migration.

## Maintained files

- [init-site.py](init-site.py): create a separate operator Git repository from an
  installed, content-identified recipe. Requires Python 3 and Git, an explicit new
  destination, site name and application domain. It verifies source hashes, refuses
  existing destinations, records the upstream baseline and creates no remote,
  commit, credential or infrastructure. See the skill's deployment guide for its
  new-site workflow; an authoring checkout without a rendered manifest is not an
  installation source. Verify with `python3 bootstrap/controller/test_init_site.py`.

- [controller_secrets.py](controller_secrets.py)

## Service credential clients

`service_access.py` supports the AI and observability access helpers. It stores one
credential per site, normalized origin and account, and requires explicit replacement. Run checks with
`python -m unittest discover -s bootstrap/controller -p test_service_access.py`.
See the [AI](../ai/README.md#windows-credential-custody) and
[observability](../observability/README.md#windows-credential-custody) guides for
imports, verification, protected reveal and migration. These clients require
Windows Credential Manager; Linux/macOS credential delivery uses the selected
controller integration described in the owning deployment guide.
