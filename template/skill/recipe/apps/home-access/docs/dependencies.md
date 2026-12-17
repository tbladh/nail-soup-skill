# Dependency policy and selected foundation

The initial identity increment uses these exact direct versions, reviewed against
NuGet metadata before adding them. Resolved dependencies are committed in lockfiles;
`tools/check.py` restores in locked mode. No external telemetry/exporter dependency
is added until the instrumentation increment; this is not a telemetry-coverage claim.

| Package | Version | Licence | Purpose |
| --- | --- | --- | --- |
| Microsoft.AspNetCore.Identity.EntityFrameworkCore | 10.0.16 | MIT | Framework identity stores/passkeys |
| Microsoft.EntityFrameworkCore.Sqlite | 10.0.16 | MIT | SQLite persistence |
| Microsoft.EntityFrameworkCore.Design | 10.0.16 | MIT | Separate development-only design project |
| Microsoft.Bcl.Cryptography | 10.0.16 | MIT | Explicit patched transitive dependency floor |
| OpenIddict.AspNetCore | 7.10.1 | Apache-2.0 | OIDC/OAuth and validation |
| OpenIddict.EntityFrameworkCore | 7.10.1 | Apache-2.0 | Durable protocol state |

Native tests use xUnit, the .NET test SDK/runner and ASP.NET Core's real-host testing
support. These are development dependencies. Keep a resolved inventory and run
NuGet advisory checks before release. Pin framework patches and update the host
runtime as well as package versions before production: a locked package list does
not update the installed shared runtime or establish a security guarantee.

Sources: [OpenIddict integration](https://documentation.openiddict.com/guides/getting-started/creating-your-own-server-instance),
[ASP.NET Core passkeys](https://learn.microsoft.com/en-us/aspnet/core/security/authentication/passkeys/?view=aspnetcore-10.0),
and the selected packages' NuGet licence metadata. Framework protocol/cryptographic
implementations own the sensitive primitives; application code owns local policy.

## Runtime and resolved licences

Controller export tooling uses Python's standard library and the official age CLI
(BSD-3-Clause). `tools/age.json` pins version 1.4.0 and upstream release SHA-256
digests for supported controller architectures. `tools/setup-age.py` verifies the
archive before installing only its executable into ignored app-local state; it
does not change system software or the service image. Export/import refuses a
different age version. This dependency is separate from the NuGet inventory.
See [the reviewed release](https://github.com/FiloSottile/age/releases/tag/v1.4.0).

`tools/dotnet-sdk.json` pins official SDK 10.0.405 artifacts and SHA-512 hashes,
including runtime 10.0.16. `tools/setup-dotnet.py` installs only under ignored local
state. `RuntimeFrameworkVersion` requires 10.0.16 for the application; installing
packages alone does not service an older shared runtime.

The explicit cryptography floor and runtime patch address
[GHSA-jhxf-6qff-p2jg](https://github.com/advisories/GHSA-jhxf-6qff-p2jg).
Keep the floor until all transitive requirements resolve a patched version.

`dependency-inventory.json` records resolved NuGet licence expressions for runtime,
native tests and design tools. They currently declare MIT, Apache-2.0 or BSD-3-Clause;
this is package metadata, not a claim about arbitrary future additions. The one
legacy xUnit abstractions metadata override is explicit and version-bound in
`tools/licence-overrides.json`. Unknown licences stop the inventory check. Review
notices/redistribution and runtime images again before a release/publication.
