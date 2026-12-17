# Installation media

Build private unattended media; the installer selects only an explicitly approved wipe-ready target. Helpers are embedded by the builder, not run as controller maintenance commands.

## Guide the operator from hardware to enrollment

If the target appears online, [discover it from the controller first](../fleet/README.md#inspect-a-reachable-host).
Use the result to decide whether to enroll the installed host or prepare media.

1. Establish which computer is being repurposed, its architecture, what must be
   preserved and its actual network connection. Keep the controller outside it.
   Use known architecture to select the image. Collect CPU and disk inventory
   directly after SSH enrollment. Before booting unattended media, obtain approval
   to erase the intended system drive on the named machine. A sole eligible
   internal drive can be identified by that description. The installer discovers
   it itself. If there are multiple eligible drives, disconnect the drives that
   are outside the approved wipe scope where practical. Otherwise, inspect through
   trusted access or a non-destructive live session and use `--disk-id` to bind the
   installer to the approved drive. Use a non-destructive live session only to
   resolve a real wipe ambiguity after checking controller-side access. Arrange
   agent access for diagnostics. Routine model, capacity and serial details can
   wait until the system is reachable.
2. Locate or download the pinned Ubuntu Server ISO and verify its checksum. Prepare
   Python 3, OpenSSH, OpenSSL and xorriso on the controller; use WSL on Windows where
   appropriate. Resolve missing tools instead of asking the operator to invent commands.
3. Prepare the site's encrypted SSH key and verify the controller can use it
   through its SSH agent. Always supply the corresponding `--public-key` in
   agent-led installs. Omitting it can trigger interactive key creation or reuse
   a default identity. Install the pinned age CLI with
   `python3 apps/home-access/tools/setup-age.py`. For agent-led setup, pass
   `--cluster` and a fresh, protected `--bootstrap-bundle` path per installation.
   The builder generates the console password and stores it in a verified
   single-record archive. Reuse the same path only to retry that installation.
   Archive coverage at this step is limited to the console credential. Preserve
   separate SSH recovery and rotate bootstrap credentials after enrollment.
   Explain the private bundle prompt and any existing Wi-Fi inputs.
4. Build the image into protected operator storage outside the checkout/installed
   skill. Identify the intended USB by capacity and device identity, explain that
   flashing erases it, then [write and verify it from the controller](#write-the-installer-usb).
   Guide the physical insert/boot-menu step for the actual machine.
5. On a seeded image, preconfigured Wi-Fi is the default unattended entry. Manual
   Wi-Fi recovery and Ethernet entries remain available in the boot menu. With no
   seed, select the manual Wi-Fi entry and enter network settings at the console.
6. After installation, remove the USB and boot the system. Discover it from the
   controller; if multicast discovery fails, use DHCP/router address information
   and explicit IP probing. Pin the new SSH host key, inspect hardware and select
   appropriate roles. Do not silently replace a previously known host identity.

At the target, the normal operator handoff is to insert the prepared USB, boot
it, answer any installer prompts and remove the media when prompted. Monitor for
the host from the controller during boot and proceed to SSH enrollment when it
appears. Keep installer shells, diagnostic commands and photos out of this flow.

Do not treat a credential prompt or an unfamiliar adapter as an inability to help.
Investigate the actual interface, rfkill state, firmware/driver and router/client
isolation. Prepare a supported driver/media change or a temporary compatible network
adapter when needed, then retry the affected stage. Firmware and physical changes
may require operator action; explain that action and continue work that does not
depend on it. Do not bypass wipe approval, SSH trust or recovery requirements.

## Write the installer USB

Write the prepared, verified installer image with an agent-operated raw image
writer that supports read-back verification. Use an available command-line
writer before considering Rufus. If a GUI cannot be operated through the
controller, switch to a supported writer or another authorized controller.

### Windows writer options

Choose a supported upstream release that the agent can operate on the controller.
These are options for the agent, so keep tool selection out of the setup prompts.

- **Raspberry Pi Imager CLI** is the preferred option for agent-run writes. Confirm
  that the release supports `--cli --sha256` and accepts the prepared raw image.
  The CLI requires administrator access and verifies the write by default.
  [Raspberry Pi command-line documentation](https://www.raspberrypi.com/documentation/computers/imager.html#write-an-image-from-the-command-line)
- **balenaEtcher** is a graphical fallback for writing and validating an Ubuntu
  ISO when the agent can operate the GUI. [Canonical's Windows guidance](https://ubuntu.com/desktop/docs/en/latest/how-to/create-a-bootable-usb-stick/) · [Etcher](https://etcher.io/)
- **USBImager** is a lightweight graphical fallback with read-back verification.
  Use the Verify option. [Debian's Windows guidance](https://www.debian.org/CD/faq/) · [USBImager](https://gitlab.com/bztsrc/usbimager/)

When qualifying a writer release for repeated use, test the actual tailored
Ubuntu Server ISO on a designated disposable USB. Verify the write and boot the
media on representative hardware before recording the release as qualified.

For an Imager CLI write, calculate the SHA-256 of the prepared image on the
controller. Resolve the authorized USB to its disk number with `Get-Disk` and, when starting from a
drive letter, `Get-Partition`. Record its serial or unique ID and capacity. Confirm
it is writable USB media, large enough for the image and neither the boot nor
the system disk. Recheck that identity immediately before passing
`\\.\PhysicalDrive<N>` to the writer. If Windows requires elevation, prepare the
command and request only the approval of the elevation prompt.

From that authorized elevated execution context, run the Imager executable with
`--cli --sha256 <prepared-image-sha256> <prepared-image> <physical-drive>`.
Wait for successful write and read-back verification before telling the operator
to boot it. Preserve the boot layout and use the tailored image directly in raw
mode. A manually booted stock installer is not required for a normal unattended
install. For Wi-Fi, build the private image with the seed before flashing.

## Build seeded Wi-Fi media

If the operator offers an existing USB for reuse, assess it before recommending
boot. Checksum matches establish the integrity of the files checked. Wi-Fi seed presence,
credential currency and boot on the target each need their own evidence.

On a mounted, readable installer USB or ISO, run the read-only check from the
recipe root:

```text
python3 bootstrap/installer/installer_network.py --inspect-media MOUNT_ROOT
```

The check reports the recognized Nail Soup seed's presence and, if valid, the
authentication mode and hidden-network flag. It never prints the SSID or
password. Credential currency stays unverified by inspection. Report that
separately. Use observed association or existing confirmation for the current
site. Ask about changes only if uncertainty affects a reuse decision.
If the seed may be stale, offer to rebuild using the
protected prompts, use the manual Wi-Fi entry if present, or use Ethernet.
Get approval of the exact USB before flashing. Keep boot and disk approval
separate from the decision to reuse or recreate media.

From the recipe root, in a protected interactive terminal:

```bash
python3 bootstrap/installer/build-installer.py --wifi \
  --public-key /protected/site-bootstrap.pub \
  --cluster example-site --bootstrap-bundle /protected/first-host.secrets.age \
  --base /protected/ubuntu-26.04.1-live-server-amd64.iso \
  --output /protected/site-wifi-amd64.iso
```

The current builder targets x64. Inspect a different architecture before selecting
media; prepare and qualify a matching image rather than pretending an x64 ISO or
driver works on it. `--wifi-auth sae` selects WPA3-only Personal authentication;
the default `psk` covers WPA Personal. `--wifi-hidden` enables a hidden SSID.
The seeded path uses DHCP. Enterprise/EAP, static addressing, captive portals or
unusual drivers require the corresponding verified network configuration/media
adaptation, not an invented PSK or a blanket refusal to proceed.

Only public SSH keys enter the ISO. Wi-Fi seed credentials are private terminal
inputs, not CLI arguments or repository configuration. The builder keeps staging
private, suppresses authoring output that could expose seeds, writes a 0600 image,
and refuses to replace an existing output. Invalid Wi-Fi inputs can be re-entered;
empty SSID or Ctrl+C cancels. Disk selection remains inside the live installer and
excludes installer, removable and USB disks. Missing wireless interfaces stop the
early setup before selecting a system disk; use the recovery entry/driver diagnosis.

The early helper installs bundled Wi-Fi support before network probing, discovers
wireless interfaces by observed sysfs capabilities, and supplies Netplan configuration
through the re-read autoinstall file. The target includes wpasupplicant and private
Netplan file permissions. See [Subiquity early commands](https://canonical-subiquity.readthedocs-hosted.com/en/latest/reference/autoinstall-reference.html#early-commands)
and [Netplan authentication](https://netplan.readthedocs.io/en/stable/netplan-yaml/#authentication).

Treat the ISO and flashed USB as secret-bearing: their Wi-Fi password is recoverable,
and they contain a console password hash. Do not publish, commit or place them in
ordinary shared artifact storage. Keep secret-bearing installer logs private too.
Never add private SSH keys, Kubernetes join tokens or vault/CA recovery keys to media.
Retain only needed protected copies, and retire installer media deliberately after
enrollment; do not silently delete recovery material or rotate the household Wi-Fi.

## Verification

```bash
python3 -B -m unittest discover -s bootstrap/installer/tests -v
```

On Linux with Netplan and xorriso, tests generate/extract synthetic ISO fixtures and
validate both PSK/SAE Netplan, observed interfaces, private output, payload checksums,
manual fallback, safe disk selection and failure cleanup. No test boots media or
wipes a device. Qualify boot, Wi-Fi association, installation and post-reboot SSH on
the designated hardware before claiming that device is ready.

Follow [the owning runbook](../../bootstrap/README.md) for prerequisites, inputs, retry
behaviour, verification and recovery. Commands run from the repository root; choose
the intended inventory explicitly. [Bootstrap index](../README.md).

## Maintained files

- [build-installer.py](build-installer.py)
- [finalize-install.py](finalize-install.py)
- [prepare-install.py](prepare-install.py)
- [installer_network.py](installer_network.py)
