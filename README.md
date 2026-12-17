# Nail Soup

Nail Soup is an AI agent skill that helps you build and run a home Kubernetes
cluster using whatever suitable hardware you happen to have lying around.

There’s an old Scandinavian folk tale called *Koka soppa på en spik* (Making
Soup from a Nail). A hungry traveler offers to make soup from a nail, and the
people who thought they had nothing to spare turn out to have a little salt,
an onion, a few potatoes and, eventually, a rather substantial piece of pork.

I had much the same experience taking stock of the computers in my house.
Perhaps you have an old laptop that worked perfectly well when you replaced
it, a desktop that’s fallen a generation or three behind, or a Raspberry Pi
you bought for a project you never quite got around to.

I built Nail Soup to see how far an agent could get with a conversation
that starts somewhere along those lines.

> [!WARNING]
> **Please read this before giving an agent access to your machines.**
> I’d only recommend letting an agent carry out the installation if you’re
> already comfortable leaving it on full access. It can make mistakes with
> the same administrative privileges you give it. Choosing the wrong disk
> can erase your files. Changing DNS on your router can leave the whole
> household unable to look up anything on the Internet.
>
> Start with an assessment. Before you let the agent write to a USB drive or
> install an operating system, check the device, serial number and capacity
> yourself. Keep a separate backup you’ve tested restoring, and make sure you
> can still administer the machines if the cluster or its DNS goes down.
> Enter passwords only in a protected prompt or credential store.

[What you’ll need](#purpose-and-scope) · [Install](#install) ·
[Try an assessment](#start-with-the-result-you-want) · [Troubleshooting](#troubleshooting)

## Purpose and scope

My starting point was wanting somewhere to run the little applications I
write in my spare time. Six months later I can generally remember what an
application does. Which machine I left it on and which port I chose for it
are another matter.

With Nail Soup you can give those applications names on your home network,
reach them over HTTPS and find them again in **Home Nexus**. **Home Access**
handles sign-in, so you can use the same account to look at graphs and logs
in **Grafana** or to explore Kubernetes in **Headlamp**.

For a new installation, start with the following.

- **One x64 computer you can erase and leave running.** An SSD and a wired
  network connection are preferable. A laptop can work if it stays awake
  with the lid closed.
- **Your regular computer** to run the agent and administer the cluster, even
  when the server is down.
- **An installer USB you can erase**, Internet access and a way to get to
  the server’s boot menu. The agent checks that the image will fit.
- **A separate drive for backups** or another independent destination with
  a supported backup and restore procedure.

The first machine runs Ubuntu Server and K3s, a lightweight distribution of
Kubernetes. It keeps track of what should be running and runs the applications
itself. You can get quite a lot of use out of a cluster of one.

Kubernetes gets more interesting when you find a use for the next computer.
If the old desktop has a suitable graphics card, for instance, you can have it
run a local language model while the laptop keeps your everyday applications
available. You could also give the Raspberry Pi a job outside the cluster as a
second DNS server. Adding another computer won’t automatically give you a
second copy of the data on the first one’s SSD.

### Why a skill?

It took me considerably longer to turn my own setup into a skill than it did
to get my cluster running. I knew which of my disks I could erase and what
else depended on my DNS server. Working out how an agent could establish
those things with someone sitting in front of a computer I’d never seen took
a little more thought.

The skill combines applications and scripts with instructions for the agent.
It can inspect the hardware, explain the choices, prepare the USB and do the
installation and troubleshooting. You decide what to keep, what to erase and
which services you want. You’ll also need to plug in the USB and boot the
machine. The agent takes it from there, adapting the plan as it learns more.

Installing the skill itself only copies instructions and executable recipes
into your chosen agent’s skills directory. When you build a cluster, the agent
sets up a separate Git repository on your administration computer for the
applications, scripts, site configuration, checklist and recovery instructions.
Updating the skill leaves that repository alone. Keep credentials and generated
controller state out of Git. If you already have a cluster, start with a
read-only assessment and keep its existing configuration and recovery access.

See [credential storage](template/skill/references/credentials.md) for Windows
Credential Manager with WSL, macOS Keychain and desktop or headless Linux,
[portable secrets and handoff](template/skill/recipe/apps/home-access/docs/portable-secrets.md)
for moving to another administration computer, and
[shared sign-in](template/skill/recipe/bootstrap/home-access/service-sso.md)
for application permissions and starting views. Services that run unattended
need their own tested way to get credentials after a restart.

### What goes into the cluster?

| Component | What it does |
| --- | --- |
| Administration computer | Uses Python, OpenSSH and Ansible to prepare Ubuntu Server media, identify the machines and verify their SSH host keys. |
| K3s and containerd | Run your applications, schedule work across available machines and provide internal networking, service DNS and persistent volumes. |
| LAN access | Local DNS, Traefik and HTTPS give applications stable addresses. You retain control of the certificate authority. |
| Storage and recovery | Encrypted backups, restore checks and password-protected exports help you recover the cluster or move administration to another computer. |
| Home Access | Manages accounts, time-limited access and a shared vault using ASP.NET Core Identity, OpenIddict and SQLite. Password login is sufficient. |
| Home Nexus | Shows the machines, applications, health checks and links to configuration and recovery instructions. |
| Grafana and collectors | Grafana displays metrics, logs and traces collected with Alloy, Mimir, Loki and Tempo. Choose coverage and retention to suit your storage. |
| Headlamp | Lets you administer Kubernetes with permissions assigned to your individual account. |
| Optional additions | Local AI, supported NVIDIA GPUs, a model server on another computer or a standalone secondary DNS server. |

You choose which services to run. Applications you develop separately can
keep their own repositories and release schedules while using the cluster’s
networking, storage, backups and monitoring.

## What happens, and in what order

The [deployment guide](template/skill/references/safe-path.md) covers the
decisions you’ll make along the way. Here’s how a new installation usually goes.

1. **Install the skill.** Choose the harness and a reviewed recipe revision. Keep
   site inputs, secrets and local work outside replaceable installed directories.
2. **Assess the site.** Distinguish new from existing installations; inventory CPU,
   RAM, architecture, disks, network and optional accelerators. Agree the desired
   services, resource budget and fallbacks before provisioning.
3. **Prepare independent administration.** Establish the controller, pinned source,
   bootstrap credentials and offline recovery custody. The initial setup cannot
   depend on a vault or DNS service that has not been installed yet.
   Initialize the operator repository with the installed recipe's
   `bootstrap/controller/init-site.py`, then run provisioning and maintenance there.
   Preserve an existing site's repository rather than creating over it.
4. **Prepare media and onboard the machines.** Identify the exact wipe-ready
   computer/internal disk and erasable USB. Download verified Ubuntu media, build
   the private ISO, verify and write the USB, then guide you through the target's
   boot menu, installation, installer removal and first boot. Discover the intended
   host and pin its SSH identity. Existing sites retain their hosts and data.
5. **Build the base.** Select the always-on control plane, install K3s and add only
   chosen workers. Establish LAN naming, ingress/TLS and persistent storage; verify
   DNS before changing router/client adoption and retain independent access.
6. **Establish recovery and observation.** Configure encrypted backups and prove
   restore. Bring up selected collectors before accepting application telemetry;
   keep absent or unassessed coverage explicit.
7. **Bring up Home Access and shared sign-in.** Bootstrap the exact human administrator,
   verify HTTPS/login and identity-state recovery, enable the vault with verified
   key custody, then complete Grafana and Headlamp SSO. Connect and protect Nexus;
   verify that it discovers the selected services and links to their actual routes.
   Store approved online secrets in the vault while retaining independent recovery.
8. **Add selected services.** Deploy optional extended observability, AI, backup DNS or
   household applications after their dependencies and resource checks. Keep each
   independently useful service independently deployable and recoverable.
9. **Check the result together.** The agent keeps a `CHECKLIST.md` in your
   site repository and returns to it whenever work resumes. Each agreed item
   needs dated evidence or an exception you explicitly approve. An exception
   records what’s missing, why it matters and who will revisit it. Check that
   your data survives a restart and that you can recover access without the
   running vault.

On one of my test installations I could sign in to Grafana quite happily,
but several graphs in Home Nexus were blank. The service forwarding the
measurements had tried to start while the Wi-Fi address was unavailable and
had given up by the time the connection came back. That’s why the checklist
includes opening the panels in Nexus and checking the time of the last
measurement. Grafana and Headlamp each get their own sign-in and permissions
checks too.

The [installed deployment guide](template/skill/references/delivery.md) explains the
stages and acceptance checks. Use [profiles and fallbacks](template/skill/references/profiles.md)
to choose a feasible subset. An existing site enters at the first required change,
after read-only assessment; it does not repeat installation or erase disks.

## Start with the result you want

Once you’ve [installed the skill](#install), try asking for an assessment.

> Use Nail Soup to see what I could build with an old Dell laptop with 16 GB
> of memory, a Raspberry Pi and a spare USB drive. I’d like to host a couple
> of web applications at home. Tell me what else I’d need and what you’d
> suggest leaving in the drawer. Don’t change anything yet.

The agent should tell you which version it’s running, what it can inspect
and what it needs to know. It should explain the options, including the
physical steps and any downloads, before you decide whether to proceed.
You can start with the recommended services, add private AI if your hardware
can handle it or leave it at the assessment.

Once you agree on the scope, the agent can handle routine work within it.
It should pause for decisions such as erasing a particular disk, for private
credential prompts and for anything you need to do in person. See
[how a session starts](template/skill/references/launch.md) and
[what to expect at handover](template/skill/references/delivery.md#use-one-outcome-contract).

New home installations normally use `apps.home.arpa`, including
`home.apps.home.arpa`. A `.test` suffix is an explicit test-environment input, not
an automatic response to finding another cluster. For parallel installations, agree
separate names, site state and network ownership before changing DNS. See
[names and coexistence](template/skill/references/profiles.md#names-and-coexistence).

If private AI is selected without a GPU, the included CPU profile provides a
bounded runtime deployment and digest-checked inference probes. Monitoring has a
restricted HTTPS Grafana access renderer. These scripts still need site inputs,
real runtime/consumer checks and the application's release prerequisites; their
presence is not a claim that every deployment or model has been qualified.

## Work with the hardware you have

For repurposing a device, the agent should lead a concrete sequence: identify what
must be preserved, designate its wipe-ready disk, locate/download the verified base
ISO, prepare the tailored image, identify/flash the USB, guide that machine's boot
menu, then observe and enroll it from the controller. Physical steps belong to the
operator; repeatable commands and diagnosis belong to the agent where tools permit.

For a Wi-Fi-only device, the builder supports `--wifi`. It prompts privately for
the SSID and password and includes them in the ISO, making seeded Wi-Fi the default
unattended boot entry while retaining manual recovery. The agent should open the
protected terminal and explain the prompts, not ask for passwords in chat or stop
because a password is required. Treat the ISO/USB as secret-bearing and keep them
out of Git and ordinary shared storage. See [the installer runbook](template/skill/recipe/bootstrap/installer/README.md).

When a device differs from expectations, inspect the actual hardware and adapt
supported media, drivers, interface selection or workload placement. Missing tools
and network discovery problems should lead to diagnosis and practical recovery,
not an immediate refusal. Do not bypass target approval or claim an untested device
has booted successfully just because its configuration rendered.

- **No dedicated GPU:** run the core normally and leave GPU-only manifests disabled.
  For optional AI, evaluate a small quantized CPU runtime or an explicitly configured
  server on another computer. Choose an integrated-GPU runtime only after verifying
  its support. A CPU route needs compatible configuration and measured memory/latency;
  it is not obtained by merely removing a GPU resource request.
- **One server or little RAM:** start with the core, limit concurrency and defer large
  models, bulk indexing and the full telemetry stack. One server is one failure
  domain. Basic observed health remains useful without an inference-based reviewer.
- **No spare DNS host:** integrate an existing independent resolver if it supports
  the required records, or keep the separate backup-resolver profile disabled.
  An in-cluster resolver is not an independent outage fallback.
- **No spare USB backup drive:** select an existing NAS or remote encrypted store
  only with the required backup adapter, independent credentials and a successful
  restore test. A second folder on the same system disk is not independent recovery.
- **Different CPU architectures:** prepare architecture-specific media and verify
  every required image/driver. The initial control-plane recipe targets x64; ARM
  expansion is conditional, not a reason to reuse an x64 image or NVIDIA playbook.

Fallbacks must preserve security and recovery requirements. New adapters or runtime
support need implementation and verification before being described as available.
External inference requires an explicit decision about data exposure and cost;
there is no silent cloud fallback.

## Services to consider next

If you’re looking for a Christmas project, consider Nail Soup my present to
you. With a bit of luck you’ll still be using what you built long after the
holidays. I’m particularly fond of the idea of having a local copy of Wikipedia.

Here are a few things you could add yourself once the cluster is running.

| Service | Purpose and a modest starting point |
| --- | --- |
| [Kiwix / offline Wikipedia](https://get.kiwix.org/en/solutions/applications/kiwix-server/) | Serve ZIM reference libraries over the LAN; begin with selected languages or smaller/text-focused editions and budget dataset storage. No GPU is needed. |
| [Paperless-ngx](https://docs.paperless-ngx.com/setup/) | Searchable document archive with OCR; limit ingestion workers and protect originals, database and document access. |
| [Immich](https://docs.immich.app/install/requirements/) | Household photo library; budget storage and background processing, with machine-learning features reduced/disabled where resources are limited. Keep an independent originals backup. |
| [Jellyfin](https://jellyfin.org/docs/general/administration/hardware-selection/) | Home media; prefer compatible direct playback on limited hardware and evaluate integrated graphics before heavy transcoding. |
| [Home Assistant](https://www.home-assistant.io/installation) | Home automation; compare a dedicated OS/VM with container deployment before choosing device/radio access and recovery arrangements. |

Read [service choices and integration](template/skill/references/services.md) when
adding an application. Kiwix has an explicit external-application configuration
hook; its application source and datasets are not bundled. Other suggestions need
their own selected release and deployment integration. Do not copy another site's
service addresses, model catalogue or data.

## Supported harnesses

Bash and PowerShell installers provide these global installation targets:

| Harness | Skill directory | Default install |
| --- | --- | --- |
| .agents (Codex) | `~/.agents/skills/nail-soup` | Yes |
| Claude Code | `~/.claude/skills/nail-soup` | Explicit selection |
| Cursor | `~/.cursor/skills/nail-soup` | Explicit selection |
| Kiro | `~/.kiro/skills/nail-soup` | Explicit selection |
| Cline | `~/.cline/skills/nail-soup` | Explicit selection |
| GitHub Copilot, native path | `~/.copilot/skills/nail-soup` | Explicit selection |
| Windsurf, native path | `~/.codeium/windsurf/skills/nail-soup` | Explicit selection |

The default installs under `.agents/skills`. Select Claude Code with `--claude`
or `-Claude`. Use `--all` or `-All` for Codex, Claude Code, Cursor, Kiro and Cline.
Copilot and Windsurf have explicit selectors. Skill discovery depends on the
installed harness version; installation checks do not establish end-to-end
invocation support in every harness.

## Install

Python 3 must be available as `python3`, `python`, or `py -3` on `PATH`.
Remote Bash installation also needs `curl` and `tar`; PowerShell uses
`Invoke-WebRequest` and `Expand-Archive`. Ordinary user-home installation does not
require administrator elevation. Cluster provisioning has separate prerequisites.

> [!WARNING]
> The default install writes to `.agents/skills/nail-soup`.
> Select other harnesses explicitly.
> Replacement overwrites the entire `nail-soup` directory for each selected harness.
> Keep site configuration, credentials and local work outside installed skill folders.
> `--yes` and `-Yes` accept replacement without prompting.

### From a checkout

Run from the repository root.

macOS, Linux, Git Bash or WSL:

```bash
bash install.sh
```

Windows PowerShell:

```powershell
.\install.ps1
```

Both commands render into a temporary directory, stage a complete copy for each
harness and swap it into place, so removed files do not linger. If activation fails
after the previous installation is moved aside, the installer attempts to restore
it. Temporary rendering and download directories are cleaned up on exit.

### One-command download

> [!WARNING]
> These commands immediately run code downloaded from the repository’s
> `main` branch. To inspect the scripts first or choose a specific revision,
> [install from a checkout](#from-a-checkout). Before letting the agent
> provision hardware, [read the full-access warning](#nail-soup).

The commands require access to the raw files and archives for
`tbladh/nail-soup-skill`.

macOS, Linux, Git Bash or WSL:

```bash
curl -fsSL https://raw.githubusercontent.com/tbladh/nail-soup-skill/main/install.sh | bash -s -- --codex
```

Windows PowerShell:

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/tbladh/nail-soup-skill/main/install.ps1))) -Codex
```

The installer downloads the repository archive, renders the skill and
installs it under `.agents/skills` by default.

## Explicit harness installs

Choose one selector to install only that harness. Multiple explicit selectors can
be combined. Each example includes checkout and download alternatives.
Run only the alternative you need.

### Codex

```bash
bash install.sh --codex --yes
curl -fsSL https://raw.githubusercontent.com/tbladh/nail-soup-skill/main/install.sh | bash -s -- --codex --yes
```

```powershell
.\install.ps1 -Codex -Yes
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/tbladh/nail-soup-skill/main/install.ps1))) -Codex -Yes
```

### Claude Code

```bash
bash install.sh --claude --yes
curl -fsSL https://raw.githubusercontent.com/tbladh/nail-soup-skill/main/install.sh | bash -s -- --claude --yes
```

```powershell
.\install.ps1 -Claude -Yes
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/tbladh/nail-soup-skill/main/install.ps1))) -Claude -Yes
```

### Cursor

```bash
bash install.sh --cursor --yes
curl -fsSL https://raw.githubusercontent.com/tbladh/nail-soup-skill/main/install.sh | bash -s -- --cursor --yes
```

```powershell
.\install.ps1 -Cursor -Yes
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/tbladh/nail-soup-skill/main/install.ps1))) -Cursor -Yes
```

### Kiro

```bash
bash install.sh --kiro --yes
curl -fsSL https://raw.githubusercontent.com/tbladh/nail-soup-skill/main/install.sh | bash -s -- --kiro --yes
```

```powershell
.\install.ps1 -Kiro -Yes
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/tbladh/nail-soup-skill/main/install.ps1))) -Kiro -Yes
```

### Cline

```bash
bash install.sh --cline --yes
curl -fsSL https://raw.githubusercontent.com/tbladh/nail-soup-skill/main/install.sh | bash -s -- --cline --yes
```

```powershell
.\install.ps1 -Cline -Yes
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/tbladh/nail-soup-skill/main/install.ps1))) -Cline -Yes
```

### GitHub Copilot native path

```bash
bash install.sh --copilot --yes
curl -fsSL https://raw.githubusercontent.com/tbladh/nail-soup-skill/main/install.sh | bash -s -- --copilot --yes
```

```powershell
.\install.ps1 -Copilot -Yes
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/tbladh/nail-soup-skill/main/install.ps1))) -Copilot -Yes
```

### Windsurf native path

```bash
bash install.sh --windsurf --yes
curl -fsSL https://raw.githubusercontent.com/tbladh/nail-soup-skill/main/install.sh | bash -s -- --windsurf --yes
```

```powershell
.\install.ps1 -Windsurf -Yes
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/tbladh/nail-soup-skill/main/install.ps1))) -Windsurf -Yes
```

## Options and overrides

| Bash | PowerShell | Effect |
| --- | --- | --- |
| `--all` | `-All` | Select the five-harness set |
| Harness selectors above | Matching named switches | Select harnesses explicitly |
| `--yes` | `-Yes` | Replace existing directories without prompting |
| `--help` | `Get-Help .\install.ps1` | Show usage |

Omitting harness selectors chooses `.agents/skills` for Codex.
`NAIL_SOUP_INSTALL_HOME` changes the home used for installation targets.
PowerShell also accepts `-InstallHome`, which takes precedence over that variable.

`NAIL_SOUP_REPO_ARCHIVE_URL` overrides the repository archive for downloaded
installers: use a `.tar.gz` archive for Bash and `.zip` for PowerShell. A checkout
uses its local files instead. Select a trusted immutable revision when you need
reproducible installation.

## Preview without changing global skills

From a checkout, install into a disposable home:

```bash
NAIL_SOUP_INSTALL_HOME="$PWD/.build/test-home" bash install.sh --codex --yes
```

```powershell
.\install.ps1 -Codex -InstallHome .build/test-home -Yes
```

The result is `.build/test-home/.agents/skills/nail-soup`. To render without
installing, use a fresh output directory:

```bash
python3 scripts/render_skill.py --repo-root . --output-dir .build/render
```

```powershell
python scripts/render_skill.py --repo-root . --output-dir .build/render
```

## Use

Start a new agent session after installation if the harness does not refresh its
skill list automatically. Select Nail Soup using the harness's skill interface,
or ask the agent to use it:

> Use Nail Soup to plan a home Kubernetes platform for my available hardware.
> Include Home Nexus and Home Access, and identify the site inputs still needed.

> Use Nail Soup to inspect this site's inventory and recovery prerequisites.
> Prepare the next deployment step without changing the cluster.

Host installation and application deployment require explicit targets, site
configuration and readiness checks. See the bundled bootstrap and operations
runbooks for component-specific procedures.

## Update and remove

Rerun the same installer with the same selectors to update. With `--yes` or `-Yes`,
the selected copies are replaced; without them, existing copies require confirmation.
Noninteractive runs skip existing installations unless replacement was requested.

To remove Nail Soup, delete only the `nail-soup` directory at each installation
path you selected. This removes the agent recipe; it does not uninstall services,
remove cluster resources or delete independently stored site data.

## Troubleshooting

- **Python is missing or opens the Microsoft Store:** install Python 3 and ensure
  a working launcher is on `PATH`. Installers skip launchers that cannot run Python 3.
- **An existing installation was skipped:** rerun interactively to confirm, or use
  `--yes` / `-Yes` after preserving any edits inside that installed directory.
- **The download returns 404:** check repository access and the selected revision,
  or use a checkout. For an alternate source, set the archive override to the
  appropriate archive format.
- **PowerShell blocks a local script:** review it and use an execution policy permitted
  by your machine's administration policy. No permanent policy change is required.
- **The agent cannot find Nail Soup:** confirm the selected target contains
  `SKILL.md`, restart the session and check the harness's discovery paths.
- **Rendering refuses an existing output directory:** choose a fresh directory.
  Installers create fresh temporary render directories automatically.

## Repository layout

See the [current file inventory](INVENTORY.md) for component ownership and file roles.

- `template/skill/`: instructions, references and the executable `recipe/`.
- `config/defaults.env`: name, title and default Bash archive URL.
- `scripts/render_skill.py`: renders instructions while preserving recipe bytes.
- `install.sh`, `install.ps1`: Bash and PowerShell installers.

Run `python check.py` to check installation and recipe syntax. On Windows the
recipe check runs in the default WSL distribution. Install Python, PyYAML and
Ansible in the Linux environment used for the check. The checks use synthetic
inputs and require no household configuration.
They use disposable homes and local HTTP archives, covering both shells when
available. They do not install into your global skill folders or contact GitHub.

## License

The original skill, recipes, source and installers use the [MIT License](LICENSE).
Third-party components retain their own licences and notices.
