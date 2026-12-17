# Skill inventory

This inventory describes the current Nail Soup repository. A complete install
includes every supported recipe. Feature selection takes place when the operator
runs the skill. The operator's inventory, credentials, data and recovery records
live outside the distribution.

## Component relationships

```mermaid
flowchart TD
  Human[Human operator] --> Readme[README.md]
  Readme --> Bash[install.sh]
  Readme --> PS[install.ps1]
  Defaults[config/defaults.env] --> Bash
  Defaults --> PS
  Bash --> Render[scripts/render_skill.py]
  PS --> Render
  Licence[LICENSE] --> Render
  Template[template/skill] --> Render
  Render --> Installed[Selected harness skill directory]
  Render --> Identity[Generated launch.json and recipe-manifest.json]
  Installed --> Skill[SKILL.md and agents/openai.yaml]
  Skill --> Refs[references — outcomes, choices, delivery, custody, safety]
  Skill --> Recipe[recipe — executable platform]
  Recipe --> Site[controller/init-site.py — operator-owned repository]
  Site --> Boot[bootstrap — component playbooks and helpers]
  Site --> Config[config — examples, pins and selected site inputs]
  Site --> Docs[docs and DEPLOYMENT.md — operating contracts]
  Boot --> Hosts[Installer, fleet, DNS, K3s, storage, ingress and GPU]
  Boot --> Ops[Home Access, Nexus, Grafana and Headlamp workflows]
  Ops --> Access[apps/home-access — identity, vault, export and recovery]
  Ops --> Nexus[apps/home-nexus — discovery, health and source explorer]
  Boot -. optional .-> Extras[AI, GPU inference and backup DNS]
  Refs -. optional suggestions .-> External[Independent household applications]
  Bridges[CLAUDE.md and Cursor rule] --> Policy[Root AGENTS.md]
  Policy --> Author[Distribution maintenance]
  QA[Root tests — installers and rendering] --> Render
  AppQA[App and bootstrap tests] --> Boot
  AppQA --> Access
  AppQA --> Nexus
```

The root instruction files govern maintenance of the distribution. The skill
instructions and references guide setup and handoff. The recipe and application
instructions govern their own components. Each component's runbook owns its
commands and recovery. The installation verification guide defines acceptance.
The single root licence travels with the recipe.

## Installed size and reading weight

Version **0.8.1** contains **320 files** and
**1,679,039 bytes** (1.60 MiB) in a single
installed skill directory. The recipe accounts for 311 files and
1,599,435 bytes. The entry point, references, metadata and generated
launch record account for the remaining 9 files and
79,604 bytes.

Measured after a PowerShell installation from a clean source snapshot into a
disposable home. Bytes are logical file sizes and include the licence, generated
metadata, code, tests and documentation. Disk allocation and site setup outputs
are outside this measurement.

### Application and script lines

Counts are physical lines, including comments and blank lines. Application
code includes C#, JavaScript, Python, HTML and CSS under the two application
directories. The EF migration and its generated metadata are shown separately.
Platform scripts are Python, shell and PowerShell under recipe/bootstrap/.
YAML, Jinja templates, service configuration and test code have their own rows.
Dependency manifests, locks, data, prose and generated build output are excluded
from the line totals.

| Installed code | Files | Lines |
| --- | ---: | ---: |
| Home Access EF migration and model snapshot | 3 | 2,194 |
| Home Access application and tools | 32 | 3,112 |
| Home Access test code | 8 | 1,336 |
| Home Nexus application and tools | 23 | 3,200 |
| Home Nexus test code | 12 | 1,243 |
| Platform script tests | 14 | 848 |
| Platform scripts and libraries | 45 | 3,939 |
| Playbooks, deployment templates and service configuration | 79 | 5,206 |
| **Installed code and deployment files** | **216** | **21,078** |

Installed application and tool code, including EF and excluding tests, totals
**8,506 lines**. The platform scripts and libraries add
**3,939 lines**. The two installers, renderer and check entry point
add 529 lines in the repository. Their packaging tests add
242 lines.

### Instruction totals

Every installed Markdown file is counted as a potential reading source, including
component references and developer guides. Words count Unicode letter and digit
runs, with internal apostrophes and hyphens kept together. Bytes count the full
file. Token estimates use o200k_base on each complete decoded file, including
front matter, Markdown and code blocks. Totals sum the individual file counts.
Actual context depends on the model, harness and sections read.

| Reading set | Words | Bytes | Est. tokens |
| --- | ---: | ---: | ---: |
| Skill entry point | 1,055 | 7,749 | 1,536 |
| Task references | 9,947 | 71,349 | 13,553 |
| Platform guides | 8,753 | 65,536 | 12,265 |
| Component runbooks | 7,387 | 55,475 | 11,531 |
| Application guides | 13,514 | 101,470 | 19,693 |
| **Installed guidance total** | 40,656 | 301,579 | 58,578 |
| Harness and launch metadata | 49 | 506 | 177 |
| Nexus runtime reviewer prompt | 698 | 4,955 | 872 |
| **Installed guidance, metadata and runtime prompt** | 41,403 | 307,040 | 59,627 |
| Repository authoring and installation guidance | 3,919 | 28,913 | 5,995 |

A fresh invocation that reads SKILL.md and launch.json uses about
**1,659 tokens** before
any task-specific material. Reading the entire launch reference as well brings
that to about **3,459 tokens**. The full installed total describes available material. The [instruction tree](SKILL-INSTRUCTION-TREE.md)
shows which files apply at each step.

### Instructions by file

#### Skill entry point

| Installed path | Words | Bytes | Est. tokens |
| --- | ---: | ---: | ---: |
| [SKILL.md](template/skill/SKILL.md) | 1,055 | 7,749 | 1,536 |

#### Task references

| Installed path | Words | Bytes | Est. tokens |
| --- | ---: | ---: | ---: |
| [references/credentials.md](template/skill/references/credentials.md) | 1,707 | 11,936 | 2,237 |
| [references/delivery.md](template/skill/references/delivery.md) | 3,525 | 25,314 | 4,842 |
| [references/launch.md](template/skill/references/launch.md) | 1,357 | 9,087 | 1,800 |
| [references/profiles.md](template/skill/references/profiles.md) | 1,365 | 10,096 | 1,865 |
| [references/safe-path.md](template/skill/references/safe-path.md) | 1,340 | 9,980 | 1,865 |
| [references/services.md](template/skill/references/services.md) | 653 | 4,936 | 944 |

#### Platform guides

| Installed path | Words | Bytes | Est. tokens |
| --- | ---: | ---: | ---: |
| [recipe/AGENTS.md](template/skill/recipe/AGENTS.md) | 334 | 2,452 | 441 |
| [recipe/DEPLOYMENT.md](template/skill/recipe/DEPLOYMENT.md) | 1,841 | 13,433 | 2,426 |
| [recipe/docs/ai-gateway.md](template/skill/recipe/docs/ai-gateway.md) | 106 | 829 | 139 |
| [recipe/docs/application-observability.md](template/skill/recipe/docs/application-observability.md) | 882 | 6,503 | 1,304 |
| [recipe/docs/application-standard.md](template/skill/recipe/docs/application-standard.md) | 517 | 4,069 | 753 |
| [recipe/docs/ca-downloads.md](template/skill/recipe/docs/ca-downloads.md) | 418 | 3,219 | 640 |
| [recipe/docs/gpu-inference.md](template/skill/recipe/docs/gpu-inference.md) | 132 | 919 | 173 |
| [recipe/docs/gpu.md](template/skill/recipe/docs/gpu.md) | 108 | 778 | 145 |
| [recipe/docs/headlamp.md](template/skill/recipe/docs/headlamp.md) | 815 | 6,079 | 1,228 |
| [recipe/docs/installation-verification.md](template/skill/recipe/docs/installation-verification.md) | 898 | 6,736 | 1,218 |
| [recipe/docs/lan-dns.md](template/skill/recipe/docs/lan-dns.md) | 153 | 1,132 | 209 |
| [recipe/docs/nexus-ux-and-reliability.md](template/skill/recipe/docs/nexus-ux-and-reliability.md) | 95 | 768 | 122 |
| [recipe/docs/nexus.md](template/skill/recipe/docs/nexus.md) | 238 | 1,852 | 332 |
| [recipe/docs/observability.md](template/skill/recipe/docs/observability.md) | 206 | 1,600 | 297 |
| [recipe/docs/operations.md](template/skill/recipe/docs/operations.md) | 290 | 2,214 | 390 |
| [recipe/docs/pi-backup-dns.md](template/skill/recipe/docs/pi-backup-dns.md) | 162 | 1,231 | 243 |
| [recipe/docs/repository-maintenance.md](template/skill/recipe/docs/repository-maintenance.md) | 339 | 2,718 | 502 |
| [recipe/docs/security-maintenance.md](template/skill/recipe/docs/security-maintenance.md) | 157 | 1,176 | 207 |
| [recipe/docs/security-worklist.md](template/skill/recipe/docs/security-worklist.md) | 1,062 | 7,828 | 1,496 |

#### Component runbooks

| Installed path | Words | Bytes | Est. tokens |
| --- | ---: | ---: | ---: |
| [recipe/bootstrap/ai/README.md](template/skill/recipe/bootstrap/ai/README.md) | 954 | 7,134 | 1,579 |
| [recipe/bootstrap/controller/README.md](template/skill/recipe/bootstrap/controller/README.md) | 367 | 2,808 | 535 |
| [recipe/bootstrap/dns/README.md](template/skill/recipe/bootstrap/dns/README.md) | 86 | 718 | 203 |
| [recipe/bootstrap/fleet/README.md](template/skill/recipe/bootstrap/fleet/README.md) | 320 | 2,342 | 473 |
| [recipe/bootstrap/gpu/README.md](template/skill/recipe/bootstrap/gpu/README.md) | 74 | 585 | 132 |
| [recipe/bootstrap/headlamp/README.md](template/skill/recipe/bootstrap/headlamp/README.md) | 86 | 739 | 177 |
| [recipe/bootstrap/home-access/README.md](template/skill/recipe/bootstrap/home-access/README.md) | 86 | 746 | 153 |
| [recipe/bootstrap/home-access/service-sso.md](template/skill/recipe/bootstrap/home-access/service-sso.md) | 973 | 7,185 | 1,375 |
| [recipe/bootstrap/installer/README.md](template/skill/recipe/bootstrap/installer/README.md) | 1,630 | 11,436 | 2,376 |
| [recipe/bootstrap/k3s/README.md](template/skill/recipe/bootstrap/k3s/README.md) | 69 | 560 | 146 |
| [recipe/bootstrap/nexus/README.md](template/skill/recipe/bootstrap/nexus/README.md) | 205 | 1,662 | 363 |
| [recipe/bootstrap/observability/grafana-sso.md](template/skill/recipe/bootstrap/observability/grafana-sso.md) | 801 | 6,039 | 1,168 |
| [recipe/bootstrap/observability/README.md](template/skill/recipe/bootstrap/observability/README.md) | 1,109 | 8,728 | 1,783 |
| [recipe/bootstrap/README.md](template/skill/recipe/bootstrap/README.md) | 139 | 1,166 | 272 |
| [recipe/bootstrap/storage/README.md](template/skill/recipe/bootstrap/storage/README.md) | 111 | 900 | 164 |
| [recipe/bootstrap/web/README.md](template/skill/recipe/bootstrap/web/README.md) | 377 | 2,727 | 632 |

#### Application guides

| Installed path | Words | Bytes | Est. tokens |
| --- | ---: | ---: | ---: |
| [recipe/apps/home-access/AGENTS.md](template/skill/recipe/apps/home-access/AGENTS.md) | 834 | 6,402 | 1,204 |
| [recipe/apps/home-access/docs/account-management.md](template/skill/recipe/apps/home-access/docs/account-management.md) | 271 | 1,923 | 336 |
| [recipe/apps/home-access/docs/architecture.md](template/skill/recipe/apps/home-access/docs/architecture.md) | 767 | 5,811 | 1,106 |
| [recipe/apps/home-access/docs/data-model.md](template/skill/recipe/apps/home-access/docs/data-model.md) | 1,131 | 9,037 | 1,796 |
| [recipe/apps/home-access/docs/dependencies.md](template/skill/recipe/apps/home-access/docs/dependencies.md) | 452 | 3,417 | 764 |
| [recipe/apps/home-access/docs/deployment.md](template/skill/recipe/apps/home-access/docs/deployment.md) | 1,404 | 10,232 | 1,971 |
| [recipe/apps/home-access/docs/identity-development.md](template/skill/recipe/apps/home-access/docs/identity-development.md) | 872 | 6,518 | 1,253 |
| [recipe/apps/home-access/docs/integration.md](template/skill/recipe/apps/home-access/docs/integration.md) | 525 | 4,076 | 736 |
| [recipe/apps/home-access/docs/operations.md](template/skill/recipe/apps/home-access/docs/operations.md) | 577 | 4,231 | 776 |
| [recipe/apps/home-access/docs/portable-secrets.md](template/skill/recipe/apps/home-access/docs/portable-secrets.md) | 1,307 | 9,774 | 1,968 |
| [recipe/apps/home-access/docs/temporary-agent.md](template/skill/recipe/apps/home-access/docs/temporary-agent.md) | 334 | 2,352 | 453 |
| [recipe/apps/home-access/docs/testing.md](template/skill/recipe/apps/home-access/docs/testing.md) | 593 | 4,500 | 884 |
| [recipe/apps/home-access/docs/threat-model.md](template/skill/recipe/apps/home-access/docs/threat-model.md) | 664 | 5,061 | 919 |
| [recipe/apps/home-access/docs/vault.md](template/skill/recipe/apps/home-access/docs/vault.md) | 820 | 5,774 | 1,113 |
| [recipe/apps/home-access/README.md](template/skill/recipe/apps/home-access/README.md) | 591 | 4,629 | 901 |
| [recipe/apps/home-nexus/AGENTS.md](template/skill/recipe/apps/home-nexus/AGENTS.md) | 302 | 2,237 | 448 |
| [recipe/apps/home-nexus/docs/architecture.md](template/skill/recipe/apps/home-nexus/docs/architecture.md) | 246 | 1,869 | 370 |
| [recipe/apps/home-nexus/docs/authentication.md](template/skill/recipe/apps/home-nexus/docs/authentication.md) | 598 | 4,248 | 826 |
| [recipe/apps/home-nexus/docs/data-model.md](template/skill/recipe/apps/home-nexus/docs/data-model.md) | 174 | 1,364 | 259 |
| [recipe/apps/home-nexus/docs/integration.md](template/skill/recipe/apps/home-nexus/docs/integration.md) | 131 | 1,016 | 195 |
| [recipe/apps/home-nexus/docs/operations.md](template/skill/recipe/apps/home-nexus/docs/operations.md) | 220 | 1,715 | 354 |
| [recipe/apps/home-nexus/docs/testing.md](template/skill/recipe/apps/home-nexus/docs/testing.md) | 202 | 1,458 | 292 |
| [recipe/apps/home-nexus/docs/threat-model.md](template/skill/recipe/apps/home-nexus/docs/threat-model.md) | 166 | 1,189 | 231 |
| [recipe/apps/home-nexus/README.md](template/skill/recipe/apps/home-nexus/README.md) | 251 | 1,971 | 425 |
| [recipe/apps/README.md](template/skill/recipe/apps/README.md) | 82 | 666 | 113 |

#### Discovery and launch metadata

| Path | Words | Bytes | Est. tokens |
| --- | ---: | ---: | ---: |
| [agents/openai.yaml](template/skill/agents/openai.yaml) | 34 | 230 | 54 |
| launch.json (generated) | 15 | 276 | 123 |

#### Nexus runtime instructions

| Path | Words | Bytes | Est. tokens |
| --- | ---: | ---: | ---: |
| [recipe/apps/home-nexus/src/review_prompt.txt](template/skill/recipe/apps/home-nexus/src/review_prompt.txt) | 698 | 4,955 | 872 |

#### Repository guidance

| Path | Words | Bytes | Est. tokens |
| --- | ---: | ---: | ---: |
| [README.md](README.md) | 3,666 | 26,979 | 5,650 |
| [AGENTS.md](AGENTS.md) | 233 | 1,782 | 307 |
| [CLAUDE.md](CLAUDE.md) | 7 | 40 | 12 |
| [.cursor/rules/repository.mdc](.cursor/rules/repository.mdc) | 13 | 112 | 26 |

## File catalogue

The catalogue lists versioned distribution inputs and repository documentation.
Each file appears once. Group counts include the inventory itself.

| Group | Files |
| --- | ---: |
| Repository root and harness bridges | 12 |
| config | 1 |
| scripts | 1 |
| template/skill | 1 |
| template/skill/agents | 1 |
| template/skill/recipe | 2 |
| template/skill/recipe/apps | 1 |
| template/skill/recipe/apps/home-access | 7 |
| template/skill/recipe/apps/home-access/deploy | 2 |
| template/skill/recipe/apps/home-access/docs | 13 |
| template/skill/recipe/apps/home-access/src | 28 |
| template/skill/recipe/apps/home-access/tests | 10 |
| template/skill/recipe/apps/home-access/tools | 18 |
| template/skill/recipe/apps/home-nexus | 3 |
| template/skill/recipe/apps/home-nexus/deploy | 8 |
| template/skill/recipe/apps/home-nexus/docs | 7 |
| template/skill/recipe/apps/home-nexus/src | 17 |
| template/skill/recipe/apps/home-nexus/tests | 12 |
| template/skill/recipe/apps/home-nexus/tools | 4 |
| template/skill/recipe/apps/home-nexus/web | 4 |
| template/skill/recipe/bootstrap | 2 |
| template/skill/recipe/bootstrap/ai | 23 |
| template/skill/recipe/bootstrap/controller | 6 |
| template/skill/recipe/bootstrap/dns | 8 |
| template/skill/recipe/bootstrap/fleet | 8 |
| template/skill/recipe/bootstrap/gpu | 5 |
| template/skill/recipe/bootstrap/headlamp | 7 |
| template/skill/recipe/bootstrap/home-access | 5 |
| template/skill/recipe/bootstrap/installer | 6 |
| template/skill/recipe/bootstrap/k3s | 5 |
| template/skill/recipe/bootstrap/nexus | 11 |
| template/skill/recipe/bootstrap/observability | 35 |
| template/skill/recipe/bootstrap/storage | 7 |
| template/skill/recipe/bootstrap/web | 15 |
| template/skill/recipe/config | 13 |
| template/skill/recipe/docs | 17 |
| template/skill/references | 6 |
| tests | 3 |
| **Total** | **334** |

### Repository root and harness bridges

| File | Role |
| --- | --- |
| [repository.mdc](.cursor/rules/repository.mdc) | Cursor project rule pointing to the root repository guidance. |
| [.gitattributes](.gitattributes) | Stable text/binary handling for repository and recipe identity. |
| [.gitignore](.gitignore) | Excludes generated state and private files at this ownership boundary. |
| [AGENTS.md](AGENTS.md) | Root instructions for maintaining and verifying the distribution. |
| [CLAUDE.md](CLAUDE.md) | Claude Code entry point pointing to the root repository guidance. |
| [INVENTORY.md](INVENTORY.md) | Current component map and catalogue of repository files. |
| [SKILL-INSTRUCTION-TREE.md](SKILL-INSTRUCTION-TREE.md) | Agent reading paths from discovery to task-specific instructions. |
| [LICENSE](LICENSE) | MIT grant for the original distribution. The renderer copies it into the recipe so it also reaches the operator repository. |
| [README.md](README.md) | Operator entry point for scope, installation and the first task. |
| [check.py](check.py) | Distribution test and recipe syntax entry point. Uses WSL for the recipe check on Windows. |
| [install.ps1](install.ps1) | PowerShell host entry point. Downloads when needed, invokes the renderer and stages selected harness copies. |
| [install.sh](install.sh) | Bash host entry point. Downloads when needed, invokes the renderer and stages selected harness copies. |

### config

| File | Role |
| --- | --- |
| [defaults.env](config/defaults.env) | Product name/version and archive default. Installer bootstrap URL remains separately embedded for raw-script startup. |

### scripts

| File | Role |
| --- | --- |
| [render_skill.py](scripts/render_skill.py) | Shared renderer for both installers. Filters generated and private inputs and writes the installed and recipe identities. |

### template/skill

| File | Role |
| --- | --- |
| [SKILL.md](template/skill/SKILL.md) | Agent entry point for choosing a task and routing to the relevant guidance. |

### template/skill/agents

| File | Role |
| --- | --- |
| [openai.yaml](template/skill/agents/openai.yaml) | Harness discovery/display metadata for the installed skill. |

### template/skill/recipe

| File | Role |
| --- | --- |
| [AGENTS.md](template/skill/recipe/AGENTS.md) | Instructions scoped to the operator recipe. Avoid duplicating parent rules. |
| [DEPLOYMENT.md](template/skill/recipe/DEPLOYMENT.md) | Deploy an application to the home LAN. Keep this document focused on its named responsibility. |

### template/skill/recipe/apps

| File | Role |
| --- | --- |
| [README.md](template/skill/recipe/apps/README.md) | Navigation and operating entry point for apps. Delegate detailed procedures to linked owners. |

### template/skill/recipe/apps/home-access

| File | Role |
| --- | --- |
| [.gitignore](template/skill/recipe/apps/home-access/.gitignore) | Excludes generated state and private files at this ownership boundary. |
| [AGENTS.md](template/skill/recipe/apps/home-access/AGENTS.md) | Instructions scoped to home-access. Avoid duplicating parent rules. |
| [HomeAccess.slnx](template/skill/recipe/apps/home-access/HomeAccess.slnx) | Solution membership for application, tests and design-time migration tooling. |
| [README.md](template/skill/recipe/apps/home-access/README.md) | Navigation and operating entry point for home-access. Delegate detailed procedures to linked owners. |
| [dependency-inventory.json](template/skill/recipe/apps/home-access/dependency-inventory.json) | Dependency and licence evidence generated by the owning inventory tool. Regenerate rather than hand-edit. |
| [dotnet-tools.json](template/skill/recipe/apps/home-access/dotnet-tools.json) | Pins the EF command-line tool. Distinct from SDK and application dependency locks. |
| [global.json](template/skill/recipe/apps/home-access/global.json) | Selects the .NET SDK for build tools. Installer manifest separately supplies verified SDK artifacts. |

### template/skill/recipe/apps/home-access/deploy

| File | Role |
| --- | --- |
| [enrollment-ingress.yaml.j2](template/skill/recipe/apps/home-access/deploy/enrollment-ingress.yaml.j2) | Rendered enrollment ingress configuration. Consumed by the owning deployment playbook. |
| [enrollment.yaml.j2](template/skill/recipe/apps/home-access/deploy/enrollment.yaml.j2) | Rendered enrollment configuration. Consumed by the owning deployment playbook. |

### template/skill/recipe/apps/home-access/docs

| File | Role |
| --- | --- |
| [account-management.md](template/skill/recipe/apps/home-access/docs/account-management.md) | Account management. Keep this document focused on its named responsibility. |
| [architecture.md](template/skill/recipe/apps/home-access/docs/architecture.md) | Architecture and decisions. Keep this document focused on its named responsibility. |
| [data-model.md](template/skill/recipe/apps/home-access/docs/data-model.md) | Data model, lifecycle and provenance. Keep this document focused on its named responsibility. |
| [dependencies.md](template/skill/recipe/apps/home-access/docs/dependencies.md) | Dependency policy and selected foundation. Keep this document focused on its named responsibility. |
| [deployment.md](template/skill/recipe/apps/home-access/docs/deployment.md) | Restricted identity enrollment. Keep this document focused on its named responsibility. |
| [identity-development.md](template/skill/recipe/apps/home-access/docs/identity-development.md) | Local identity setup and recovery. Keep this document focused on its named responsibility. |
| [integration.md](template/skill/recipe/apps/home-access/docs/integration.md) | Application integration contract. Keep this document focused on its named responsibility. |
| [operations.md](template/skill/recipe/apps/home-access/docs/operations.md) | Operations, release and recovery. Keep this document focused on its named responsibility. |
| [portable-secrets.md](template/skill/recipe/apps/home-access/docs/portable-secrets.md) | Portable secrets and controller handoff. Keep this document focused on its named responsibility. |
| [temporary-agent.md](template/skill/recipe/apps/home-access/docs/temporary-agent.md) | Time-bounded administrator identity. Keep this document focused on its named responsibility. |
| [testing.md](template/skill/recipe/apps/home-access/docs/testing.md) | Testing. Keep this document focused on its named responsibility. |
| [threat-model.md](template/skill/recipe/apps/home-access/docs/threat-model.md) | Threat model and verification obligations. Keep this document focused on its named responsibility. |
| [vault.md](template/skill/recipe/apps/home-access/docs/vault.md) | Human vault and key custody. Keep this document focused on its named responsibility. |

### template/skill/recipe/apps/home-access/src

| File | Role |
| --- | --- |
| [HomeAccess.csproj](template/skill/recipe/apps/home-access/src/HomeAccess/HomeAccess.csproj) | Build and dependency boundary for the Home Access project. |
| [AccessUser.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Identity/AccessUser.cs) | Access User implementation in the Identity subsystem. |
| [AccountEndpoints.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Identity/AccountEndpoints.cs) | Account Endpoints implementation in the Identity subsystem. |
| [AccountProvisioner.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Identity/AccountProvisioner.cs) | Account Provisioner implementation in the Identity subsystem. |
| [ClientRegistration.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Identity/ClientRegistration.cs) | Client Registration implementation in the Identity subsystem. |
| [ControllerCommands.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Identity/ControllerCommands.cs) | Controller Commands implementation in the Identity subsystem. |
| [IdentityHosting.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Identity/IdentityHosting.cs) | Identity Hosting implementation in the Identity subsystem. |
| [IdentitySessions.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Identity/IdentitySessions.cs) | Identity Sessions implementation in the Identity subsystem. |
| [OpenIdEndpoints.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Identity/OpenIdEndpoints.cs) | Open Id Endpoints implementation in the Identity subsystem. |
| [PrivateState.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Identity/PrivateState.cs) | Private State implementation in the Identity subsystem. |
| [AccessDbContext.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Persistence/AccessDbContext.cs) | Access Db Context implementation in the Persistence subsystem. |
| [20261215093636_InitialSchema.Designer.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Persistence/Migrations/20261215093636_InitialSchema.Designer.cs) | EF metadata associated with the initial schema. |
| [20261215093636_InitialSchema.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Persistence/Migrations/20261215093636_InitialSchema.cs) | Initial EF migration that creates the supported Home Access schema. |
| [AccessDbContextModelSnapshot.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Persistence/Migrations/AccessDbContextModelSnapshot.cs) | EF current schema model used to generate subsequent migrations. |
| [Program.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Program.cs) | Program implementation in the HomeAccess subsystem. |
| [launchSettings.json](template/skill/recipe/apps/home-access/src/HomeAccess/Properties/launchSettings.json) | Launch settings machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |
| [VaultCrypto.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Vault/VaultCrypto.cs) | Vault Crypto implementation in the Vault subsystem. |
| [VaultEndpoints.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Vault/VaultEndpoints.cs) | Vault Endpoints implementation in the Vault subsystem. |
| [VaultModels.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Vault/VaultModels.cs) | Vault Models implementation in the Vault subsystem. |
| [VaultService.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Vault/VaultService.cs) | Vault Service implementation in the Vault subsystem. |
| [VaultTransfer.cs](template/skill/recipe/apps/home-access/src/HomeAccess/Vault/VaultTransfer.cs) | Vault Transfer implementation in the Vault subsystem. |
| [appsettings.Development.json](template/skill/recipe/apps/home-access/src/HomeAccess/appsettings.Development.json) | Appsettings.development machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |
| [appsettings.json](template/skill/recipe/apps/home-access/src/HomeAccess/appsettings.json) | Appsettings machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |
| [packages.lock.json](template/skill/recipe/apps/home-access/src/HomeAccess/packages.lock.json) | Dependency lock for this specific .NET project. Restore is locked independently of other projects. |
| [account.css](template/skill/recipe/apps/home-access/src/HomeAccess/wwwroot/assets/account.css) | Account styles for its owning application. |
| [account.js](template/skill/recipe/apps/home-access/src/HomeAccess/wwwroot/assets/account.js) | Account browser behavior for its owning application. |
| [password-tools.js](template/skill/recipe/apps/home-access/src/HomeAccess/wwwroot/assets/password-tools.js) | Password tools browser behavior for its owning application. |
| [vault.js](template/skill/recipe/apps/home-access/src/HomeAccess/wwwroot/assets/vault.js) | Vault browser behavior for its owning application. |

### template/skill/recipe/apps/home-access/tests

| File | Role |
| --- | --- |
| [HomeAccess.Tests.csproj](template/skill/recipe/apps/home-access/tests/HomeAccess.Tests/HomeAccess.Tests.csproj) | Build and dependency boundary for the Home Access.Tests project. |
| [IdentityTests.cs](template/skill/recipe/apps/home-access/tests/HomeAccess.Tests/IdentityTests.cs) | Regression coverage for Identity Tests. Owned by the component under test. |
| [SharingTests.cs](template/skill/recipe/apps/home-access/tests/HomeAccess.Tests/SharingTests.cs) | Regression coverage for Sharing Tests. Owned by the component under test. |
| [TransferTests.cs](template/skill/recipe/apps/home-access/tests/HomeAccess.Tests/TransferTests.cs) | Regression coverage for Transfer Tests. Owned by the component under test. |
| [VaultTests.cs](template/skill/recipe/apps/home-access/tests/HomeAccess.Tests/VaultTests.cs) | Regression coverage for Vault Tests. Owned by the component under test. |
| [packages.lock.json](template/skill/recipe/apps/home-access/tests/HomeAccess.Tests/packages.lock.json) | Dependency lock for this specific .NET project. Restore is locked independently of other projects. |
| [test_ingress_policy.py](template/skill/recipe/apps/home-access/tests/test_ingress_policy.py) | Regression coverage for ingress policy. Owned by the component under test. |
| [test_password_tools.cjs](template/skill/recipe/apps/home-access/tests/test_password_tools.cjs) | Regression coverage for password tools. Owned by the component under test. |
| [test_scaffold.py](template/skill/recipe/apps/home-access/tests/test_scaffold.py) | Regression coverage for scaffold. Owned by the component under test. |
| [test_vault_portable.py](template/skill/recipe/apps/home-access/tests/test_vault_portable.py) | Regression coverage for vault portable. Owned by the component under test. |

### template/skill/recipe/apps/home-access/tools

| File | Role |
| --- | --- |
| [DesignTimeFactory.cs](template/skill/recipe/apps/home-access/tools/HomeAccess.Design/DesignTimeFactory.cs) | Design Time Factory implementation in the HomeAccess.Design subsystem. |
| [HomeAccess.Design.csproj](template/skill/recipe/apps/home-access/tools/HomeAccess.Design/HomeAccess.Design.csproj) | Build and dependency boundary for the Home Access.Design project. |
| [Program.cs](template/skill/recipe/apps/home-access/tools/HomeAccess.Design/Program.cs) | Program implementation in the HomeAccess.Design subsystem. |
| [packages.lock.json](template/skill/recipe/apps/home-access/tools/HomeAccess.Design/packages.lock.json) | Dependency lock for this specific .NET project. Restore is locked independently of other projects. |
| [age.json](template/skill/recipe/apps/home-access/tools/age.json) | Age machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |
| [build-container.py](template/skill/recipe/apps/home-access/tools/build-container.py) | Build a pinned OCI archive without Docker or a registry push; no credentials included. |
| [check.py](template/skill/recipe/apps/home-access/tools/check.py) | Build and check local identity and disabled-mode exposure; no secrets or cluster access needed. |
| [container.json](template/skill/recipe/apps/home-access/tools/container.json) | Container machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |
| [controller-remote.py](template/skill/recipe/apps/home-access/tools/controller-remote.py) | Interactive account provisioning through the inventory's pinned management SSH. |
| [dependency-inventory.py](template/skill/recipe/apps/home-access/tools/dependency-inventory.py) | Check or regenerate the resolved package/licence inventory from locked packages. |
| [dotnet-sdk.json](template/skill/recipe/apps/home-access/tools/dotnet-sdk.json) | Dotnet sdk machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |
| [licence-overrides.json](template/skill/recipe/apps/home-access/tools/licence-overrides.json) | Licence overrides machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |
| [run.py](template/skill/recipe/apps/home-access/tools/run.py) | Run the built local application or an interactive controller command with its patched runtime. |
| [setup-age.py](template/skill/recipe/apps/home-access/tools/setup-age.py) | Install the checksum-pinned official age CLI in app-local controller state; no system changes. |
| [setup-dotnet.py](template/skill/recipe/apps/home-access/tools/setup-dotnet.py) | Install the checksum-pinned development SDK locally; never changes system .NET. |
| [vault-transfer.py](template/skill/recipe/apps/home-access/tools/vault-transfer.py) | Export selected vault records to password-encrypted age files; import and offline handoff. |
| [vault_portable.py](template/skill/recipe/apps/home-access/tools/vault_portable.py) | Portable secret records and private file handling; no cluster or credential-store access. |
| [verify-enrollment.py](template/skill/recipe/apps/home-access/tools/verify-enrollment.py) | Read-only enrollment acceptance on its owning control host; no credential reads. |

### template/skill/recipe/apps/home-nexus

| File | Role |
| --- | --- |
| [.gitignore](template/skill/recipe/apps/home-nexus/.gitignore) | Excludes generated state and private files at this ownership boundary. |
| [AGENTS.md](template/skill/recipe/apps/home-nexus/AGENTS.md) | Instructions scoped to home-nexus. Avoid duplicating parent rules. |
| [README.md](template/skill/recipe/apps/home-nexus/README.md) | Navigation and operating entry point for home-nexus. Delegate detailed procedures to linked owners. |

### template/skill/recipe/apps/home-nexus/deploy

| File | Role |
| --- | --- |
| [ingress.yaml.j2](template/skill/recipe/apps/home-nexus/deploy/ingress.yaml.j2) | Rendered ingress configuration. Consumed by the owning deployment playbook. |
| [nexus-security.yaml.j2](template/skill/recipe/apps/home-nexus/deploy/nexus-security.yaml.j2) | Rendered nexus security configuration. Consumed by the owning deployment playbook. |
| [nexus.yaml.j2](template/skill/recipe/apps/home-nexus/deploy/nexus.yaml.j2) | Rendered nexus configuration. Consumed by the owning deployment playbook. |
| [service-domain-tasks.yml](template/skill/recipe/apps/home-nexus/deploy/service-domain-tasks.yml) | Resolve service discovery domains from the selected site before mutation. Parameterized component workflow. |
| [service.yaml](template/skill/recipe/apps/home-nexus/deploy/service.yaml) | Service declarative Kubernetes resource. Applied by the component workflow. |
| [tasks.yml](template/skill/recipe/apps/home-nexus/deploy/tasks.yml) | Require the existing control plane. Parameterized component workflow. |
| [web.yaml.j2](template/skill/recipe/apps/home-nexus/deploy/web.yaml.j2) | Rendered web configuration. Consumed by the owning deployment playbook. |
| [workload.yaml.j2](template/skill/recipe/apps/home-nexus/deploy/workload.yaml.j2) | Rendered workload configuration. Consumed by the owning deployment playbook. |

### template/skill/recipe/apps/home-nexus/docs

| File | Role |
| --- | --- |
| [architecture.md](template/skill/recipe/apps/home-nexus/docs/architecture.md) | Architecture. Keep this document focused on its named responsibility. |
| [authentication.md](template/skill/recipe/apps/home-nexus/docs/authentication.md) | Home Access login. Keep this document focused on its named responsibility. |
| [data-model.md](template/skill/recipe/apps/home-nexus/docs/data-model.md) | Data and provenance. Keep this document focused on its named responsibility. |
| [integration.md](template/skill/recipe/apps/home-nexus/docs/integration.md) | Integration. Keep this document focused on its named responsibility. |
| [operations.md](template/skill/recipe/apps/home-nexus/docs/operations.md) | Release and recovery. Keep this document focused on its named responsibility. |
| [testing.md](template/skill/recipe/apps/home-nexus/docs/testing.md) | Testing. Keep this document focused on its named responsibility. |
| [threat-model.md](template/skill/recipe/apps/home-nexus/docs/threat-model.md) | Threat boundaries. Keep this document focused on its named responsibility. |

### template/skill/recipe/apps/home-nexus/src

| File | Role |
| --- | --- |
| [access_observer.py](template/skill/recipe/apps/home-nexus/src/access_observer.py) | Local public-key fingerprints and configuration digests; never key values/comments. |
| [catalog.py](template/skill/recipe/apps/home-nexus/src/catalog.py) | Technology definitions with optional operator-owned site explanations. |
| [dns-host-status.py](template/skill/recipe/apps/home-nexus/src/dns-host-status.py) | LAN-restricted, credential-free status for the standalone DNS host. |
| [dns_probe.py](template/skill/recipe/apps/home-nexus/src/dns_probe.py) | Bounded DNS A/AAAA observations for explicitly configured LAN resolvers. |
| [freshness.py](template/skill/recipe/apps/home-nexus/src/freshness.py) | Conservative release/advisory assessment and bounded agent briefing. |
| [go_buildinfo.py](template/skill/recipe/apps/home-nexus/src/go_buildinfo.py) | Read modern Go inline build metadata without executing the inspected binary. |
| [host-observer.py](template/skill/recipe/apps/home-nexus/src/host-observer.py) | Write allowlisted operational facts; never credentials, journals or inventory. |
| [observability.py](template/skill/recipe/apps/home-nexus/src/observability.py) | Allowlisted, sampled health history. No logs, credentials or model conclusions. |
| [review.py](template/skill/recipe/apps/home-nexus/src/review.py) | Persist projected observations; build hourly packets; review through scoped LiteLLM. |
| [review_health.py](template/skill/recipe/apps/home-nexus/src/review_health.py) | Deterministic reviewer freshness; agent prose never establishes health. |
| [review_prompt.txt](template/skill/recipe/apps/home-nexus/src/review_prompt.txt) | Agent overview prompt. Deterministic observations remain the health authority. |
| [security-host.py](template/skill/recipe/apps/home-nexus/src/security-host.py) | Local APT evidence only; never installs packages or refreshes repositories. |
| [security-relay.py](template/skill/recipe/apps/home-nexus/src/security-relay.py) | Relay only a sanitized host report to one dedicated ConfigMap. No host commands. |
| [server.py](template/skill/recipe/apps/home-nexus/src/server.py) | Read-only, deliberately projected cluster status for the LAN nexus. |
| [service_domains.py](template/skill/recipe/apps/home-nexus/src/service_domains.py) | Validate site-owned service discovery domains and derive the ordinary default. |
| [service_errors.py](template/skill/recipe/apps/home-nexus/src/service_errors.py) | Bounded error aggregates from classified logs and backend service/pod states. |
| [worklist.py](template/skill/recipe/apps/home-nexus/src/worklist.py) | Deterministic findings + persistent agent workflow. Workflow is never evidence. |

### template/skill/recipe/apps/home-nexus/tests

| File | Role |
| --- | --- |
| [test_build_content.py](template/skill/recipe/apps/home-nexus/tests/test_build_content.py) | Regression coverage for build content. Owned by the component under test. |
| [test_catalog.py](template/skill/recipe/apps/home-nexus/tests/test_catalog.py) | Regression coverage for catalog. Owned by the component under test. |
| [test_dns_probe.py](template/skill/recipe/apps/home-nexus/tests/test_dns_probe.py) | Regression coverage for dns probe. Owned by the component under test. |
| [test_freshness.py](template/skill/recipe/apps/home-nexus/tests/test_freshness.py) | Regression coverage for freshness. Owned by the component under test. |
| [test_go_buildinfo.py](template/skill/recipe/apps/home-nexus/tests/test_go_buildinfo.py) | Regression coverage for go buildinfo. Owned by the component under test. |
| [test_observability.py](template/skill/recipe/apps/home-nexus/tests/test_observability.py) | Regression coverage for observability. Owned by the component under test. |
| [test_publish_catalog.py](template/skill/recipe/apps/home-nexus/tests/test_publish_catalog.py) | Regression coverage for publish catalog. Owned by the component under test. |
| [test_review.py](template/skill/recipe/apps/home-nexus/tests/test_review.py) | Regression coverage for review. Owned by the component under test. |
| [test_review_signals.py](template/skill/recipe/apps/home-nexus/tests/test_review_signals.py) | Regression coverage for review signals. Owned by the component under test. |
| [test_server.py](template/skill/recipe/apps/home-nexus/tests/test_server.py) | Regression coverage for server. Owned by the component under test. |
| [test_ui.cjs](template/skill/recipe/apps/home-nexus/tests/test_ui.cjs) | Regression coverage for ui. Owned by the component under test. |
| [test_worklist.py](template/skill/recipe/apps/home-nexus/tests/test_worklist.py) | Regression coverage for worklist. Owned by the component under test. |

### template/skill/recipe/apps/home-nexus/tools

| File | Role |
| --- | --- |
| [build-content.py](template/skill/recipe/apps/home-nexus/tools/build-content.py) | Build a fixed allowlist of public source templates, never live controller files. |
| [check.py](template/skill/recipe/apps/home-nexus/tools/check.py) | Run local Nexus checks without credentials, cluster access or deployment. |
| [publish-catalog.py](template/skill/recipe/apps/home-nexus/tools/publish-catalog.py) | Prepare an optimistic catalogue-only patch, preserving deployed app code/assets. |
| [verify.py](template/skill/recipe/apps/home-nexus/tools/verify.py) | Read-only smoke checks for the deployed nexus, with normal CA validation. |

### template/skill/recipe/apps/home-nexus/web

| File | Role |
| --- | --- |
| [home.css](template/skill/recipe/apps/home-nexus/web/home.css) | Home styles for its owning application. |
| [home.html](template/skill/recipe/apps/home-nexus/web/home.html) | Home browser entry markup for Nexus. |
| [nginx.conf](template/skill/recipe/apps/home-nexus/web/nginx.conf) | Nexus HTTP serving and browser security policy. Render selected service origins before deployment. |
| [status.js](template/skill/recipe/apps/home-nexus/web/status.js) | Status browser behavior for its owning application. |

### template/skill/recipe/bootstrap

| File | Role |
| --- | --- |
| [README.md](template/skill/recipe/bootstrap/README.md) | Navigation and operating entry point for bootstrap. Delegate detailed procedures to linked owners. |
| [check.py](template/skill/recipe/bootstrap/check.py) | Checks Python, shell, local references and Ansible syntax with synthetic targets. |

### template/skill/recipe/bootstrap/ai

| File | Role |
| --- | --- |
| [README.md](template/skill/recipe/bootstrap/ai/README.md) | Navigation and operating entry point for ai. Delegate detailed procedures to linked owners. |
| [ai-access.py](template/skill/recipe/bootstrap/ai/ai-access.py) | Site-scoped service credentials. See the owning README for commands. |
| [ai-backup.yml](template/skill/recipe/bootstrap/ai/ai-backup.yml) | Include consistent AI application state in encrypted backups. Parameterized component workflow. |
| [ai-bootstrap.py](template/skill/recipe/bootstrap/ai/ai-bootstrap.py) | Issue separate inference-only gateway keys over verified LAN HTTPS. |
| [ai-container.apparmor](template/skill/recipe/bootstrap/ai/ai-container.apparmor) | Scoped container confinement profile installed by the AI and telemetry playbooks. |
| [ai-gateway-config.yaml.j2](template/skill/recipe/bootstrap/ai/ai-gateway-config.yaml.j2) | Rendered ai gateway config configuration. Consumed by the owning deployment playbook. |
| [ai-gateway-routing.yml](template/skill/recipe/bootstrap/ai/ai-gateway-routing.yml) | Reconcile gateway routing and tokenizers without touching credentials or databases. Parameterized component workflow. |
| [ai-gateway.yaml.j2](template/skill/recipe/bootstrap/ai/ai-gateway.yaml.j2) | Rendered ai gateway configuration. Consumed by the owning deployment playbook. |
| [ai-gateway.yml](template/skill/recipe/bootstrap/ai/ai-gateway.yml) | Deploy the shared LAN AI gateway and chat interface. Parameterized component workflow. |
| [ai-secrets.py](template/skill/recipe/bootstrap/ai/ai-secrets.py) | Create protected local bootstrap credentials; never print their values. |
| [ai-snapshot.py](template/skill/recipe/bootstrap/ai/ai-snapshot.py) | Consistent AI database snapshots before the existing encrypted backup job. |
| [ai-tokenizers.tasks.yml](template/skill/recipe/bootstrap/ai/ai-tokenizers.tasks.yml) | Create the public tokenizer artifact directory. Parameterized component workflow. |
| [ai-verify.py](template/skill/recipe/bootstrap/ai/ai-verify.py) | Bounded live gateway integration checks; never print credentials or user conversations. |
| [cpu-inference.py](template/skill/recipe/bootstrap/ai/cpu-inference.py) | Render a bounded private CPU Ollama profile and exercise it through a local forward. |
| [gpu-inference-preemption-check.yml](template/skill/recipe/bootstrap/ai/gpu-inference-preemption-check.yml) | Gpu inference preemption check shared Ansible tasks. Called by component playbooks rather than operated independently. |
| [gpu-inference-start.sh](template/skill/recipe/bootstrap/ai/gpu-inference-start.sh) | Gpu inference start Linux host operation. Retain separate OS entry point and its owner. |
| [gpu-inference-verify.py](template/skill/recipe/bootstrap/ai/gpu-inference-verify.py) | Checks the configured GPU model through the site gateway and chat interface. |
| [gpu-inference.yaml.j2](template/skill/recipe/bootstrap/ai/gpu-inference.yaml.j2) | Rendered gpu inference configuration. Consumed by the owning deployment playbook. |
| [gpu-inference.yml](template/skill/recipe/bootstrap/ai/gpu-inference.yml) | Install the scoped runtime profile on GPU workers. Parameterized component workflow. |
| [site_endpoints.py](template/skill/recipe/bootstrap/ai/site_endpoints.py) | Resolve public AI URLs from the owning site's non-secret configuration. |
| [test_access_location.py](template/skill/recipe/bootstrap/ai/tests/test_access_location.py) | Regression coverage for access location. Owned by the component under test. |
| [test_cpu_inference.py](template/skill/recipe/bootstrap/ai/tests/test_cpu_inference.py) | Regression coverage for cpu inference. Owned by the component under test. |
| [test_site_endpoints.py](template/skill/recipe/bootstrap/ai/tests/test_site_endpoints.py) | Regression coverage for site endpoints. Owned by the component under test. |

### template/skill/recipe/bootstrap/controller

| File | Role |
| --- | --- |
| [README.md](template/skill/recipe/bootstrap/controller/README.md) | Navigation and operating entry point for controller. Delegate detailed procedures to linked owners. |
| [controller_secrets.py](template/skill/recipe/bootstrap/controller/controller_secrets.py) | Access the administration computer's managed credential store. |
| [init-site.py](template/skill/recipe/bootstrap/controller/init-site.py) | Create an independently versioned operator repository from an installed recipe. |
| [service_access.py](template/skill/recipe/bootstrap/controller/service_access.py) | Site-scoped Windows credentials, private reveal and bounded HTTPS checks. |
| [test_init_site.py](template/skill/recipe/bootstrap/controller/test_init_site.py) | Regression coverage for init site. Owned by the component under test. |
| [test_service_access.py](template/skill/recipe/bootstrap/controller/test_service_access.py) | Regression coverage for service access. Owned by the component under test. |

### template/skill/recipe/bootstrap/dns

| File | Role |
| --- | --- |
| [README.md](template/skill/recipe/bootstrap/dns/README.md) | Navigation and operating entry point for dns. Delegate detailed procedures to linked owners. |
| [lan-dns.yml](template/skill/recipe/bootstrap/dns/lan-dns.yml) | Serve optional LAN application DNS outside Kubernetes. Parameterized component workflow. |
| [pi-dns-flash.ps1](template/skill/recipe/bootstrap/dns/pi-dns-flash.ps1) | Pi dns flash Windows media/controller operation. Separate OS entry point is justified. |
| [pi-dns-handoff.py](template/skill/recipe/bootstrap/dns/pi-dns-handoff.py) | Rotate the Pi host identity through a held, pre-pinned bootstrap session. |
| [pi-dns-image.py](template/skill/recipe/bootstrap/dns/pi-dns-image.py) | Download a signed Ubuntu Pi image and customize its FAT seed offline. |
| [pi-dns-prepare.py](template/skill/recipe/bootstrap/dns/pi-dns-prepare.py) | Prepare private cloud-init files for one headless Pi; never print credentials. |
| [pi-dns-retire-seed.py](template/skill/recipe/bootstrap/dns/pi-dns-retire-seed.py) | Run as root on the enrolled Pi after independently verifying permanent SSH. |
| [pi-dns-status.yml](template/skill/recipe/bootstrap/dns/pi-dns-status.yml) | Observe the independent DNS host without cluster credentials. Parameterized component workflow. |

### template/skill/recipe/bootstrap/fleet

| File | Role |
| --- | --- |
| [README.md](template/skill/recipe/bootstrap/fleet/README.md) | Navigation and operating entry point for fleet. Delegate detailed procedures to linked owners. |
| [automation.yml](template/skill/recipe/bootstrap/fleet/automation.yml) | Enroll the authorized host automation account. Parameterized component workflow. |
| [maintenance-reboot.yml](template/skill/recipe/bootstrap/fleet/maintenance-reboot.yml) | Reboot explicitly selected enrolled hosts one at a time. Parameterized component workflow. |
| [maintenance-snapshot.py](template/skill/recipe/bootstrap/fleet/maintenance-snapshot.py) | Root-only pre-upgrade SQLite snapshot; encrypted restic backup and scratch restore. |
| [management-route.yml](template/skill/recipe/bootstrap/fleet/management-route.yml) | Keep the control plane on its wired management route with guarded rollback. Parameterized component workflow. |
| [platform-security.yml](template/skill/recipe/bootstrap/fleet/platform-security.yml) | Maintain pinned infrastructure controller security releases. Parameterized component workflow. |
| [probe.py](template/skill/recipe/bootstrap/fleet/probe.py) | Read hardware facts over verified SSH and write a K3s inventory. |
| [security-packages.yml](template/skill/recipe/bootstrap/fleet/security-packages.yml) | Apply observed APT security candidates on explicitly selected hosts. Parameterized component workflow. |

### template/skill/recipe/bootstrap/gpu

| File | Role |
| --- | --- |
| [README.md](template/skill/recipe/bootstrap/gpu/README.md) | Navigation and operating entry point for gpu. Delegate detailed procedures to linked owners. |
| [gpu-cuda-test.yaml](template/skill/recipe/bootstrap/gpu/gpu-cuda-test.yaml) | Gpu cuda test declarative Kubernetes resource. Applied by the component workflow. |
| [gpu-host.yml](template/skill/recipe/bootstrap/gpu/gpu-host.yml) | Install the signed NVIDIA compute stack on selected workers. Parameterized component workflow. |
| [gpu-plugin.yaml](template/skill/recipe/bootstrap/gpu/gpu-plugin.yaml) | Gpu plugin declarative Kubernetes resource. Applied by the component workflow. |
| [gpu-verify.yml](template/skill/recipe/bootstrap/gpu/gpu-verify.yml) | Validate the GPU host before enabling scheduling. Parameterized component workflow. |

### template/skill/recipe/bootstrap/headlamp

| File | Role |
| --- | --- |
| [README.md](template/skill/recipe/bootstrap/headlamp/README.md) | Navigation and operating entry point for headlamp. Delegate detailed procedures to linked owners. |
| [headlamp-api-oidc.yml](template/skill/recipe/bootstrap/headlamp/headlamp-api-oidc.yml) | Add narrowly scoped OIDC authentication without replacing controller credentials. Parameterized component workflow. |
| [headlamp-backend-check.py](template/skill/recipe/bootstrap/headlamp/headlamp-backend-check.py) | Check native authorization over an ephemeral management-only port-forward. |
| [headlamp-client.py](template/skill/recipe/bootstrap/headlamp/headlamp-client.py) | Register the Headlamp PKCE client; preserve its protected encrypted-backup custody. |
| [headlamp-client.yml](template/skill/recipe/bootstrap/headlamp/headlamp-client.yml) | Register the Headlamp client and preserve encrypted independent recovery. Parameterized component workflow. |
| [headlamp.yaml.j2](template/skill/recipe/bootstrap/headlamp/headlamp.yaml.j2) | Rendered headlamp configuration. Consumed by the owning deployment playbook. |
| [headlamp.yml](template/skill/recipe/bootstrap/headlamp/headlamp.yml) | Deploy Headlamp native SSO and exact-subject Kubernetes administration. Parameterized component workflow. |

### template/skill/recipe/bootstrap/home-access

| File | Role |
| --- | --- |
| [README.md](template/skill/recipe/bootstrap/home-access/README.md) | Navigation and operating entry point for home-access. Delegate detailed procedures to linked owners. |
| [home-access-backup.py](template/skill/recipe/bootstrap/home-access/home-access-backup.py) | Quiesced identity snapshot, encrypted Restic backup and isolated key/schema drill. |
| [home-access-backup.yml](template/skill/recipe/bootstrap/home-access/home-access-backup.yml) | Install private identity backup and isolated restore checks. Parameterized component workflow. |
| [home-access.yml](template/skill/recipe/bootstrap/home-access/home-access.yml) | Stage the isolated Home Access enrollment service. Parameterized component workflow. |
| [service-sso.md](template/skill/recipe/bootstrap/home-access/service-sso.md) | Service sign-in and authorization. Keep this document focused on its named responsibility. |

### template/skill/recipe/bootstrap/installer

| File | Role |
| --- | --- |
| [README.md](template/skill/recipe/bootstrap/installer/README.md) | Navigation and operating entry point for installer. Delegate detailed procedures to linked owners. |
| [build-installer.py](template/skill/recipe/bootstrap/installer/build-installer.py) | Build the shared unattended Ubuntu installer for x64 home servers. |
| [finalize-install.py](template/skill/recipe/bootstrap/installer/finalize-install.py) | Apply first-boot settings to the installed system before leaving the installer. |
| [installer_network.py](template/skill/recipe/bootstrap/installer/installer_network.py) | Validate protected Wi-Fi input and bind Netplan to observed wireless interfaces. |
| [prepare-install.py](template/skill/recipe/bootstrap/installer/prepare-install.py) | Choose a disk and unique hostname inside Ubuntu's live installer. |
| [test_installer.py](template/skill/recipe/bootstrap/installer/tests/test_installer.py) | Regression coverage for installer. Owned by the component under test. |

### template/skill/recipe/bootstrap/k3s

| File | Role |
| --- | --- |
| [README.md](template/skill/recipe/bootstrap/k3s/README.md) | Navigation and operating entry point for k3s. Delegate detailed procedures to linked owners. |
| [k3s-install.yml](template/skill/recipe/bootstrap/k3s/k3s-install.yml) | Load the version-controlled K3s release pins. Parameterized component workflow. |
| [k3s-upgrade-node.yml](template/skill/recipe/bootstrap/k3s/k3s-upgrade-node.yml) | Inspect the installed version and enforce one-minor upgrade steps. Parameterized component workflow. |
| [k3s-upgrade.yml](template/skill/recipe/bootstrap/k3s/k3s-upgrade.yml) | Validate the explicitly chosen K3s upgrade release. Parameterized component workflow. |
| [k3s.yml](template/skill/recipe/bootstrap/k3s/k3s.yml) | Validate the cluster inventory and host assignments. Parameterized component workflow. |

### template/skill/recipe/bootstrap/nexus

| File | Role |
| --- | --- |
| [README.md](template/skill/recipe/bootstrap/nexus/README.md) | Navigation and operating entry point for nexus. Delegate detailed procedures to linked owners. |
| [nexus-catalog.yml](template/skill/recipe/bootstrap/nexus/nexus-catalog.yml) | Publish only curated application catalogue and selected source references. Parameterized component workflow. |
| [nexus-preview.yml](template/skill/recipe/bootstrap/nexus/nexus-preview.yml) | Validate nexus manifests without changing the cluster. Parameterized component workflow. |
| [nexus-review-bootstrap.py](template/skill/recipe/bootstrap/nexus/nexus-review-bootstrap.py) | Issue/reconcile one inference-only reviewer key; never print its value. |
| [nexus-review-update.yml](template/skill/recipe/bootstrap/nexus/nexus-review-update.yml) | Update the existing reviewer without changing credentials or its hourly schedule. Parameterized component workflow. |
| [nexus-review.yml](template/skill/recipe/bootstrap/nexus/nexus-review.yml) | Retain node journals and observe local access metadata. Parameterized component workflow. |
| [nexus-security.yml](template/skill/recipe/bootstrap/nexus/nexus-security.yml) | Observe local security update evidence without installing packages. Parameterized component workflow. |
| [nexus-sso.py](template/skill/recipe/bootstrap/nexus/nexus-sso.py) | Provision the Nexus OIDC client without displaying machine credentials. |
| [nexus-sso.yml](template/skill/recipe/bootstrap/nexus/nexus-sso.yml) | Register the exact Nexus client and preserve private recovery. Parameterized component workflow. |
| [nexus-ui.yml](template/skill/recipe/bootstrap/nexus/nexus-ui.yml) | Deploy Home Nexus independently of certificate downloads. Parameterized component workflow. |
| [nexus.yml](template/skill/recipe/bootstrap/nexus/nexus.yml) | Maintain the read-only nexus observations and explanations. Parameterized component workflow. |

### template/skill/recipe/bootstrap/observability

| File | Role |
| --- | --- |
| [README.md](template/skill/recipe/bootstrap/observability/README.md) | Navigation and operating entry point for observability. Delegate detailed procedures to linked owners. |
| [alloy-package-tasks.yml](template/skill/recipe/bootstrap/observability/alloy-package-tasks.yml) | Alloy package tasks shared Ansible tasks. Called by component playbooks rather than operated independently. |
| [alloy-update.yml](template/skill/recipe/bootstrap/observability/alloy-update.yml) | Update pinned host Alloy while preserving collector configuration and WAL. Parameterized component workflow. |
| [alloy.config.j2](template/skill/recipe/bootstrap/observability/alloy.config.j2) | Rendered alloy.config configuration. Consumed by the owning deployment playbook. |
| [application-targets.yml](template/skill/recipe/bootstrap/observability/application-targets.yml) | Reconcile application scrape targets without redeploying shared services. Parameterized component workflow. |
| [component-update.yml](template/skill/recipe/bootstrap/observability/component-update.yml) | Update one installed observability service without touching sibling lifecycles. Parameterized component workflow. |
| [grafana-bootstrap.py](template/skill/recipe/bootstrap/observability/grafana-bootstrap.py) | Create/reconcile an Editor and verify native authentication before LAN exposure. |
| [grafana-client.py](template/skill/recipe/bootstrap/observability/grafana-client.py) | Prepare Grafana's existing-framework OIDC client and protected delivery copy. |
| [grafana-ingress.py](template/skill/recipe/bootstrap/observability/grafana-ingress.py) | Render restricted Grafana HTTPS access; no credentials, mutation or public collectors. |
| [grafana-publish-tasks.yml](template/skill/recipe/bootstrap/observability/grafana-publish-tasks.yml) | Require the site's Grafana origin and operator networks. Parameterized component workflow. |
| [grafana-publish.yml](template/skill/recipe/bootstrap/observability/grafana-publish.yml) | Publish only the verified authenticated Grafana UI. Parameterized component workflow. |
| [grafana-sso-check-tasks.yml](template/skill/recipe/bootstrap/observability/grafana-sso-check-tasks.yml) | Verify the applied Grafana identity boundary and revoke changed admissions. Parameterized component workflow. |
| [grafana-sso-check.py](template/skill/recipe/bootstrap/observability/grafana-sso-check.py) | Check applied provider/credential pickup and reconcile existing Grafana sessions. |
| [grafana-sso-render-tasks.yml](template/skill/recipe/bootstrap/observability/grafana-sso-render-tasks.yml) | Reset optional Grafana authentication render arguments. Parameterized component workflow. |
| [grafana-sso.md](template/skill/recipe/bootstrap/observability/grafana-sso.md) | Grafana with Home Access. Keep this document focused on its named responsibility. |
| [grafana-sso.yml](template/skill/recipe/bootstrap/observability/grafana-sso.yml) | Prepare Grafana identity integration with verified recovery. Parameterized component workflow. |
| [grafana_defaults.py](template/skill/recipe/bootstrap/observability/grafana_defaults.py) | Establish a shared starting dashboard without overwriting chosen preferences. |
| [grafana_sso.py](template/skill/recipe/bootstrap/observability/grafana_sso.py) | Validated Grafana/Home Access configuration; never accepts credential values. |
| [observability-access.py](template/skill/recipe/bootstrap/observability/observability-access.py) | Site-scoped service credentials. See the owning README for commands. |
| [observability-access.yml](template/skill/recipe/bootstrap/observability/observability-access.yml) | Prepare recoverable Grafana native sign-in before publishing a route. Parameterized component workflow. |
| [observability-backup.py](template/skill/recipe/bootstrap/observability/observability-backup.py) | Encrypted USB snapshots; online SQLite copies and quiesced LGTM volumes. |
| [observability-backup.yml](template/skill/recipe/bootstrap/observability/observability-backup.yml) | Protect retained operations evidence and telemetry before enabling reviews. Parameterized component workflow. |
| [observability-build.py](template/skill/recipe/bootstrap/observability/observability-build.py) | Build pinned, internal-only LGTM resources. No runtime secrets in output. |
| [observability-secrets.py](template/skill/recipe/bootstrap/observability/observability-secrets.py) | Create missing local Grafana credentials; preserve existing values and store mode. |
| [observability-verify.py](template/skill/recipe/bootstrap/observability/observability-verify.py) | Read private telemetry APIs and assert actual log/metric/trace arrival. |
| [observability-verify.yml](template/skill/recipe/bootstrap/observability/observability-verify.yml) | Verify actual private telemetry and reviewer output. Parameterized component workflow. |
| [observability.yml](template/skill/recipe/bootstrap/observability/observability.yml) | Deploy modest single-node LGTM services with persistent SSD volumes. Parameterized component workflow. |
| [telemetry-relay.py](template/skill/recipe/bootstrap/observability/telemetry-relay.py) | Write-only LAN telemetry relay for the standalone Pi; no query or proxy API. |
| [test_backup_scope.py](template/skill/recipe/bootstrap/observability/tests/test_backup_scope.py) | Regression coverage for backup scope. Owned by the component under test. |
| [test_build.py](template/skill/recipe/bootstrap/observability/tests/test_build.py) | Regression coverage for build. Owned by the component under test. |
| [test_controller_location.py](template/skill/recipe/bootstrap/observability/tests/test_controller_location.py) | Regression coverage for controller location. Owned by the component under test. |
| [test_grafana_access.py](template/skill/recipe/bootstrap/observability/tests/test_grafana_access.py) | Regression coverage for grafana access. Owned by the component under test. |
| [test_grafana_defaults.py](template/skill/recipe/bootstrap/observability/tests/test_grafana_defaults.py) | Regression coverage for grafana defaults. Owned by the component under test. |
| [test_grafana_sessions.py](template/skill/recipe/bootstrap/observability/tests/test_grafana_sessions.py) | Regression coverage for grafana sessions. Owned by the component under test. |
| [test_grafana_sso.py](template/skill/recipe/bootstrap/observability/tests/test_grafana_sso.py) | Regression coverage for grafana sso. Owned by the component under test. |

### template/skill/recipe/bootstrap/storage

| File | Role |
| --- | --- |
| [README.md](template/skill/recipe/bootstrap/storage/README.md) | Navigation and operating entry point for storage. Delegate detailed procedures to linked owners. |
| [backup-k3s.sh](template/skill/recipe/bootstrap/storage/backup-k3s.sh) | Backup k3s Linux host operation. Retain separate OS entry point and its owner. |
| [backup.yml](template/skill/recipe/bootstrap/storage/backup.yml) | Set up the attached drive for nightly K3s backups. Parameterized component workflow. |
| [usb-volume.yaml.j2](template/skill/recipe/bootstrap/storage/usb-volume.yaml.j2) | Rendered usb volume configuration. Consumed by the owning deployment playbook. |
| [usb-volume.yml](template/skill/recipe/bootstrap/storage/usb-volume.yml) | Expose a capped local volume on the attached backup drive. Parameterized component workflow. |
| [verify-k3s-backup.py](template/skill/recipe/bootstrap/storage/verify-k3s-backup.py) | Verify a Restic K3s snapshot in a private scratch directory without replacing live state. |
| [wikipedia-volume.yml](template/skill/recipe/bootstrap/storage/wikipedia-volume.yml) | Allocate isolated replaceable Wikipedia storage on the existing USB disk. Parameterized component workflow. |

### template/skill/recipe/bootstrap/web

| File | Role |
| --- | --- |
| [README.md](template/skill/recipe/bootstrap/web/README.md) | Navigation and operating entry point for web. Delegate detailed procedures to linked owners. |
| [apps-ingress.yml](template/skill/recipe/bootstrap/web/apps-ingress.yml) | Provide shared application TLS. Parameterized component workflow. |
| [ca-downloads-tasks.yml](template/skill/recipe/bootstrap/web/ca-downloads-tasks.yml) | Shared certificate download rollout used by site trust and standalone CA maintenance. |
| [ca-downloads.yaml.j2](template/skill/recipe/bootstrap/web/ca-downloads.yaml.j2) | Rendered ca downloads configuration. Consumed by the owning deployment playbook. |
| [ca-downloads.yml](template/skill/recipe/bootstrap/web/ca-downloads.yml) | Deploy public certificate downloads independently of Home Nexus. Parameterized component workflow. |
| [demo-app.yaml.j2](template/skill/recipe/bootstrap/web/demo-app.yaml.j2) | Rendered demo app configuration. Consumed by the owning deployment playbook. |
| [demo.yml](template/skill/recipe/bootstrap/web/demo.yml) | Deploy and verify a replicated LAN test service. Parameterized component workflow. |
| [make-site-ca.py](template/skill/recipe/bootstrap/web/make-site-ca.py) | Issue site HTTPS certificates using a local encrypted CA key. |
| [site-trust.html.j2](template/skill/recipe/bootstrap/web/site-trust.html.j2) | Rendered site trust.html configuration. Consumed by the owning deployment playbook. |
| [site-trust.yaml.j2](template/skill/recipe/bootstrap/web/site-trust.yaml.j2) | Rendered site trust configuration. Consumed by the owning deployment playbook. |
| [site-trust.yml](template/skill/recipe/bootstrap/web/site-trust.yml) | Deploy certificate downloads and shared ingress integration. Parameterized component workflow. |
| [site-web.conf](template/skill/recipe/bootstrap/web/site-web.conf) | Site web. A concrete consumer and operating owner must be established before retaining this file. |
| [test_site_ca.py](template/skill/recipe/bootstrap/web/test_site_ca.py) | Regression coverage for site ca. Owned by the component under test. |
| [web-isolation-verify.py](template/skill/recipe/bootstrap/web/web-isolation-verify.py) | Verify CA/Nexus isolation on the control plane; optionally exercise both rollouts. |
| [web-isolation-verify.yml](template/skill/recipe/bootstrap/web/web-isolation-verify.yml) | Verify CA and Nexus deployment isolation. Parameterized component workflow. |

### template/skill/recipe/config

| File | Role |
| --- | --- |
| [ai-gateway.example.json](template/skill/recipe/config/ai-gateway.example.json) | Empty gateway input example for site-selected backends, CIDRs and application domain. |
| [dns-resolvers.json](template/skill/recipe/config/dns-resolvers.json) | Dns resolvers machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |
| [gpu-inference.json](template/skill/recipe/config/gpu-inference.json) | Gpu inference machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |
| [grafana-sso.example.json](template/skill/recipe/config/grafana-sso.example.json) | Grafana sso.example machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |
| [headlamp-access.example.json](template/skill/recipe/config/headlamp-access.example.json) | Headlamp access.example machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |
| [k3s-releases.json](template/skill/recipe/config/k3s-releases.json) | K3s releases machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |
| [nexus-access.example.json](template/skill/recipe/config/nexus-access.example.json) | Nexus access.example machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |
| [nexus-auth-proxy.json](template/skill/recipe/config/nexus-auth-proxy.json) | Nexus auth proxy machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |
| [nexus-review.json](template/skill/recipe/config/nexus-review.json) | Nexus review machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |
| [observability-targets.json](template/skill/recipe/config/observability-targets.json) | Observability targets machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |
| [observability.json](template/skill/recipe/config/observability.json) | Observability machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |
| [platform-security.json](template/skill/recipe/config/platform-security.json) | Platform security machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |
| [wikipedia-app.json](template/skill/recipe/config/wikipedia-app.json) | Wikipedia app machine-readable configuration, example or version pin. Keep data separate from secrets and executable logic. |

### template/skill/recipe/docs

| File | Role |
| --- | --- |
| [ai-gateway.md](template/skill/recipe/docs/ai-gateway.md) | Optional AI gateway. Keep this document focused on its named responsibility. |
| [application-observability.md](template/skill/recipe/docs/application-observability.md) | Connect an application to shared observability. Keep this document focused on its named responsibility. |
| [application-standard.md](template/skill/recipe/docs/application-standard.md) | Repository-owned application standard. Keep this document focused on its named responsibility. |
| [ca-downloads.md](template/skill/recipe/docs/ca-downloads.md) | Public certificate download service. Keep this document focused on its named responsibility. |
| [gpu-inference.md](template/skill/recipe/docs/gpu-inference.md) | Optional preemptible inference worker. Keep this document focused on its named responsibility. |
| [gpu.md](template/skill/recipe/docs/gpu.md) | Optional GPU support. Keep this document focused on its named responsibility. |
| [headlamp.md](template/skill/recipe/docs/headlamp.md) | Headlamp SSO and Kubernetes administration. Keep this document focused on its named responsibility. |
| [installation-verification.md](template/skill/recipe/docs/installation-verification.md) | Installation verification. Keep this document focused on its named responsibility. |
| [lan-dns.md](template/skill/recipe/docs/lan-dns.md) | LAN names and trust. Keep this document focused on its named responsibility. |
| [nexus-ux-and-reliability.md](template/skill/recipe/docs/nexus-ux-and-reliability.md) | Operational evidence and reliability. Keep this document focused on its named responsibility. |
| [nexus.md](template/skill/recipe/docs/nexus.md) | Home Nexus. Keep this document focused on its named responsibility. |
| [observability.md](template/skill/recipe/docs/observability.md) | Shared observability. Keep this document focused on its named responsibility. |
| [operations.md](template/skill/recipe/docs/operations.md) | Platform operations. Keep this document focused on its named responsibility. |
| [pi-backup-dns.md](template/skill/recipe/docs/pi-backup-dns.md) | Standalone backup DNS. Keep this document focused on its named responsibility. |
| [repository-maintenance.md](template/skill/recipe/docs/repository-maintenance.md) | Critical repository reviews and script hygiene. Keep this document focused on its named responsibility. |
| [security-maintenance.md](template/skill/recipe/docs/security-maintenance.md) | Security maintenance. Keep this document focused on its named responsibility. |
| [security-worklist.md](template/skill/recipe/docs/security-worklist.md) | Infrastructure remediation work list. Keep this document focused on its named responsibility. |

### template/skill/references

| File | Role |
| --- | --- |
| [credentials.md](template/skill/references/credentials.md) | Controller custody options and verification for supported hosts. |
| [delivery.md](template/skill/references/delivery.md) | Operator decisions, physical setup, deployment sequence and service handoff. |
| [launch.md](template/skill/references/launch.md) | Human orientation and selection of the starting task. |
| [profiles.md](template/skill/references/profiles.md) | Component selection and prerequisites. |
| [safe-path.md](template/skill/references/safe-path.md) | Decision boundaries for risky operations and preservation of recovery. |
| [services.md](template/skill/references/services.md) | Optional independent services the operator can choose during setup. |

### tests

| File | Role |
| --- | --- |
| [test_installers.py](tests/test_installers.py) | Regression coverage for installers. Owned by the component under test. |
| [test_render.py](tests/test_render.py) | Regression coverage for render. Owned by the component under test. |
| [test_site_independence.py](tests/test_site_independence.py) | Regression coverage for site independence. Owned by the component under test. |

## Generated and site-owned files

The renderer writes launch.json and recipe/recipe-manifest.json. The site
initializer writes SITE.md, README.md, .gitignore and .recipe-origin.json. Build
outputs, caches, Git internals and preview folders stay outside the installed
recipe. Site addresses, host keys, credentials and recovery material belong to
the selected site.

Run the repository check described in README.md to verify packaging and recipe
syntax. Component runbooks describe the checks for deployed services. Update the
inventory and diagrams when tracked files or component boundaries change.
Refresh the measurements when the installed payload or reading sources change.
