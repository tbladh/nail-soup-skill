#!/usr/bin/env python3
"""Build the shared unattended Ubuntu installer for x64 home servers."""

import argparse
import getpass
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import sys
import uuid
from datetime import datetime, timezone
from installer_network import validate_wifi


BASE_NAME = "ubuntu-26.04.1-live-server-amd64.iso"
BASE_SHA256 = "cc8a95cde20f6ced61a322420de00f10cc3c90ced545daa46cb9c1a117f1d927"


def build_config(disk_id, public_key, password_hash, keyboard, timezone, automation_public_key=None):
    match = {"serial": disk_id} if disk_id else {"path": "/dev/nail-soup-auto-target"}
    finalize = ["python3", "/cdrom/nail-soup-finalize.py"]
    if automation_public_key:
        finalize.extend(["--automation-public-key", automation_public_key])
    return {
        "autoinstall": {
            "version": 1,
            "early-commands": [["python3", "/cdrom/nail-soup-install.py"]],
            "late-commands": [finalize],
            "locale": "en_US.UTF-8",
            "keyboard": {"layout": keyboard},
            "timezone": timezone,
            "refresh-installer": {"update": False},
            "identity": {
                "realname": "Nail Soup",
                "hostname": "home-node",
                "username": "infra",
                "password": password_hash,
            },
            "storage": {"layout": {"name": "direct", "match": match}, "swap": {"size": 0}},
            "ssh": {
                "install-server": True,
                "authorized-keys": [public_key],
                "allow-pw": False,
            },
            "updates": "security",
            "packages": ["avahi-daemon", "pciutils"],
            "shutdown": "poweroff",
            "user-data": {
                "write_files": [
                    {
                        "path": "/etc/systemd/logind.conf.d/60-nail-soup.conf",
                        "permissions": "0644",
                        "content": (
                            "[Login]\nHandleLidSwitch=ignore\n"
                            "HandleLidSwitchExternalPower=ignore\nHandleLidSwitchDocked=ignore\n"
                        ),
                    },
                    {
                        "path": "/etc/ssh/sshd_config.d/00-nail-soup.conf",
                        "permissions": "0644",
                        "content": "PasswordAuthentication no\nKbdInteractiveAuthentication no\n",
                    },
                    {
                        "path": "/etc/avahi/services/nail-soup.service",
                        "permissions": "0644",
                        "content": (
                            '<?xml version="1.0" standalone="no"?>\n'
                            '<!DOCTYPE service-group SYSTEM "avahi-service.dtd">\n'
                            '<service-group><name replace-wildcards="yes">%h</name>'
                            '<service><type>_nail-soup._tcp</type><port>22</port></service>'
                            '</service-group>\n'
                        ),
                    },
                ],
            },
        },
    }


def default_public_key():
    root = Path(__file__).resolve().parents[2]
    if (root / ".recipe-origin.json").exists() or (root / "SITE.md").exists():
        raise ValueError("Supply the site's verified --public-key for this installation.")
    private_key = Path.home() / ".ssh/nail-soup"
    public_key = private_key.with_suffix(".pub")
    if public_key.is_file():
        return public_key
    if not os.isatty(0):
        raise SystemExit("Run the builder in a terminal to set up the SSH key, or pass --public-key")
    if private_key.is_file():
        print(f"Recovering the public key for {private_key}…", flush=True)
        recovered = subprocess.check_output(["ssh-keygen", "-y", "-f", private_key], text=True)
        with public_key.open("x") as output:
            output.write(recovered)
    else:
        private_key.parent.mkdir(mode=0o700, exist_ok=True)
        print(f"Creating a dedicated SSH key at {private_key}. Choose a passphrase when prompted.", flush=True)
        subprocess.run(["ssh-keygen", "-t", "ed25519", "-f", private_key, "-C", "nail-soup"], check=True)
    return public_key


def read_public_key(path):
    public_key = path.read_text().strip()
    if not public_key.startswith("ssh-ed25519 ") or len(public_key.splitlines()) != 1:
        raise ValueError(f"Expected a single Ed25519 public key in {path}")
    subprocess.run(["ssh-keygen", "-lf", path], stdout=subprocess.DEVNULL, check=True)
    return public_key


def write_installer_iso(base, output, settings, wifi=None):
    if wifi is not None:
        validate_wifi(wifi)
    with tempfile.TemporaryDirectory(prefix=".home-node-", dir=output.parent) as temp:
        work = Path(temp)
        config = work / "autoinstall.yaml"
        config.write_text(json.dumps(settings, indent=2) + "\n"); config.chmod(0o600)
        wifi_config = work / "autoinstall-wifi.yaml"
        wifi_settings = json.loads(json.dumps(settings))
        manual_settings = json.loads(json.dumps(settings))
        manual_settings['autoinstall']['interactive-sections'] = ['network']
        manual_settings['autoinstall']['packages'] = list(dict.fromkeys([*manual_settings['autoinstall']['packages'], 'wpasupplicant']))
        if wifi is None:
            wifi_settings = manual_settings
        else:
            wifi_settings['autoinstall']['early-commands'][0].extend(['--wifi-seed', '/cdrom/nail-soup-wifi.json'])
            wifi_settings['autoinstall']['packages'] = list(dict.fromkeys([*wifi_settings['autoinstall']['packages'], 'wpasupplicant']))
        wifi_config.write_text(json.dumps(wifi_settings, indent=2) + "\n"); wifi_config.chmod(0o600)
        script = Path(__file__).with_name("prepare-install.py")
        grub = work / "grub.cfg"
        checksums = work / "md5sum.txt"
        subprocess.run([
            "xorriso", "-indev", base, "-osirrox", "on",
            "-extract", "/boot/grub/grub.cfg", grub, "-extract", "/md5sum.txt", checksums,
        ], check=True)
        grub.chmod(0o644)
        checksums.chmod(0o644)
        boot_config = grub.read_text()
        kernel_line = "linux  /casper/vmlinuz  ---"
        menu_end = "\ngrub_platform\n"
        if boot_config.count(kernel_line) != 1 or boot_config.count(menu_end) != 1:
            raise ValueError("The verified base ISO has an unexpected GRUB configuration")
        boot_config = boot_config.replace(kernel_line, "linux  /casper/vmlinuz autoinstall noprompt ---")
        boot_config = boot_config.replace('menuentry "Try or Install Ubuntu Server"', 'menuentry "Install Nail Soup over Ethernet (erases disk)"')
        wifi_entry = (
            '\nmenuentry "Install Nail Soup over Wi-Fi (erases disk)" --id=nail-soup-wifi {\n'
            '    set gfxpayload=keep\n'
            '    linux /casper/vmlinuz subiquity.autoinstallpath=/cdrom/autoinstall-wifi.yaml ---\n'
            '    initrd /casper/initrd\n'
            '}\n'
        )
        if wifi is not None:
            wifi_entry = wifi_entry.replace('subiquity.autoinstallpath=', 'autoinstall noprompt subiquity.autoinstallpath=')
            wifi_entry += (
                '\nmenuentry "Install Nail Soup with manual Wi-Fi (erases disk)" {\n'
                '    set gfxpayload=keep\n'
                '    linux /casper/vmlinuz subiquity.autoinstallpath=/cdrom/autoinstall-wifi-manual.yaml ---\n'
                '    initrd /casper/initrd\n}\n')
        boot_config = boot_config.replace(menu_end, wifi_entry + menu_end)
        if wifi is not None:
            boot_config += '\nset default=nail-soup-wifi\n'
        grub.write_text(boot_config)
        sums = [line for line in checksums.read_text().splitlines() if not line.endswith("  ./boot/grub/grub.cfg")]
        payload = {
            "boot/grub/grub.cfg": grub,
            "autoinstall.yaml": config,
            "autoinstall-wifi.yaml": wifi_config,
            "nail-soup-install.py": script,
            "nail-soup-finalize.py": Path(__file__).with_name("finalize-install.py"),
            "installer_network.py": Path(__file__).with_name("installer_network.py"),
        }
        if wifi is not None:
            seed = work / 'nail-soup-wifi.json'
            seed.write_text(json.dumps(wifi, ensure_ascii=False) + '\n'); seed.chmod(0o600)
            manual = work / 'autoinstall-wifi-manual.yaml'
            manual.write_text(json.dumps(manual_settings, indent=2) + '\n'); manual.chmod(0o600)
            payload.update({'nail-soup-wifi.json': seed, 'autoinstall-wifi-manual.yaml': manual})
        for iso_path, path in payload.items():
            sums.append(f"{hashlib.md5(path.read_bytes()).hexdigest()}  ./{iso_path}")
        checksums.write_text("\n".join(sums) + "\n")
        files = [arg for iso_path, path in payload.items() for arg in ("-map", path, f"/{iso_path}")]
        image = work / "installer.iso"
        result = subprocess.run([
            "xorriso", "-indev", base, "-outdev", image,
            *files, "-map", checksums, "/md5sum.txt",
            "-boot_image", "any", "replay",
            "-compliance", "no_emul_toc", "-padding", "included", "-end",
        ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode:
            raise ValueError('ISO authoring failed. No output published; private staging was removed. Check base image compatibility and available space.')
        image.chmod(0o600)
        os.link(image, output)


def bootstrap_password(bundle, cluster):
    """Keep the per-install console credential in an offline portable archive."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "apps/home-access/tools"))
    import vault_portable as portable

    if not bundle.name.endswith(".secrets.age") or bundle.is_symlink():
        raise ValueError("Choose a protected .secrets.age path for this installation.")
    purpose = "Ubuntu bootstrap console"
    if bundle.exists():
        print("Unlock the existing bootstrap bundle to resume this installation.", flush=True)
        document = portable.decrypt(bundle)
        if document["clusterId"] != cluster or len(document["records"]) != 1:
            raise ValueError("Expected this site's single-record bootstrap bundle.")
        payload = document["records"][0]["payload"]
        if (payload["kind"] != "credential" or payload["username"] != "infra"
                or payload.get("context") != {"clusterId": cluster, "purpose": purpose}):
            raise ValueError("The bundle does not identify this site's bootstrap console.")
        return payload["password"]

    password = secrets.token_urlsafe(32)
    payload = dict(kind="credential", title=purpose, username="infra", password=password,
                   note="", url="", material=None, custodyReference=None,
                   context={"clusterId": cluster, "purpose": purpose})
    document = dict(format="home-access-secrets", schema=1, profile="handoff", clusterId=cluster,
                    archiveId=str(uuid.uuid4()), sourceVaultId=str(uuid.uuid4()),
                    createdAt=datetime.now(timezone.utc).isoformat(),
                    records=[dict(id=str(uuid.uuid4()), revision=1, payload=payload)])
    portable.encrypt(document, bundle)
    return password


def main():
    downloads = Path.home() / "Downloads"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--disk-id", help="Optional exact udev ID_SERIAL override for one machine")
    parser.add_argument("--public-key", type=Path, help="Use an existing Ed25519 public key file")
    parser.add_argument("--bootstrap-bundle", type=Path, help="Create or resume a protected per-install .secrets.age console credential")
    parser.add_argument("--cluster", help="Site identifier for the bootstrap bundle")
    parser.add_argument("--automation-public-key", type=Path, help="Authorize a dedicated SSH key for passwordless host administration")
    parser.add_argument("--base", type=Path, default=downloads / BASE_NAME)
    parser.add_argument("--output", type=Path, default=downloads / "nail-soup-amd64.iso")
    parser.add_argument("--keyboard", default="us", help="Console keyboard layout (default: us)")
    parser.add_argument("--timezone", default="Etc/UTC", help="IANA timezone (default: Etc/UTC)")
    parser.add_argument('--wifi', action='store_true', help='Prompt privately for Wi-Fi credentials and make seeded Wi-Fi the default boot entry')
    parser.add_argument('--wifi-auth', choices=('psk', 'sae'), default='psk', help='Personal-network authentication; sae for WPA3-only networks')
    parser.add_argument('--wifi-hidden', action='store_true', help='The seeded wireless network does not broadcast its SSID')
    args = parser.parse_args()
    if args.bootstrap_bundle and (not args.cluster or not args.public_key):
        parser.error("--bootstrap-bundle requires --cluster and the site's --public-key")
    if not args.wifi and (args.wifi_hidden or args.wifi_auth != 'psk'):
        parser.error('Wi-Fi authentication/hidden options require --wifi.')

    if args.disk_id is not None and (
        not args.disk_id or args.disk_id != args.disk_id.strip()
        or any(c in args.disk_id for c in "*?[]\n\r")
    ):
        parser.error("--disk-id requires the exact ID_SERIAL value without a wildcard")

    for executable in ("xorriso", "ssh-keygen", "openssl"):
        if shutil.which(executable) is None:
            parser.error(f"Install {executable} and try again")

    output = args.output.expanduser().resolve()
    if Path(__file__).resolve().parents[2] in output.parents:
        parser.error("Store the installer image outside this repository")
    if output.exists():
        parser.error(f"Output already exists: {output}")
    if not output.parent.is_dir():
        parser.error(f"Output directory does not exist: {output.parent}")

    base = args.base.expanduser().resolve()
    print(f"Checking {base.name} against the published Ubuntu checksum…", flush=True)
    digest = hashlib.sha256()
    with base.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != BASE_SHA256:
        parser.error(f"Base ISO checksum did not match {BASE_NAME}")

    key_path = args.public_key.expanduser() if args.public_key else default_public_key()
    public_key = read_public_key(key_path)
    automation_key = read_public_key(args.automation_public_key.expanduser()) if args.automation_public_key else None
    if automation_key and automation_key.split()[:2] == public_key.split()[:2]:
        parser.error("Provide a separate SSH key for the automation account")

    if not sys.stdin.isatty():
        raise ValueError('Open this builder in an interactive terminal for protected password prompts; do not send credentials in chat or command arguments.')
    print('Enter secrets only in this terminal. The ISO and flashed media must remain private; the Wi-Fi password is recoverable from a seeded image.')
    if args.bootstrap_bundle:
        if not sys.stdout.isatty() or not sys.stderr.isatty():
            parser.error("Use a private terminal without output redirection for bundle creation.")
        password = bootstrap_password(args.bootstrap_bundle.expanduser(), args.cluster)
    else:
        password = getpass.getpass("New Ubuntu console and sudo password for infra: ")
        if not password or password != getpass.getpass("Repeat password: "):
            parser.error("Enter the same nonempty password twice")
    if any(char in password for char in "\r\n\0"):
        parser.error("Invalid console credential.")
    password_hash = subprocess.run(
        ["openssl", "passwd", "-6", "-stdin"],
        input=password + "\n", text=True, capture_output=True, check=True,
    ).stdout.strip()
    del password

    wifi = None
    if args.wifi:
        while True:
            print('Enter the Wi-Fi network name (hidden input), then its password twice. Empty network name cancels.')
            ssid = getpass.getpass('Wi-Fi SSID: ')
            if not ssid:
                raise ValueError('Wi-Fi setup cancelled; no image written.')
            secret = getpass.getpass('Wi-Fi password: ')
            if secret != getpass.getpass('Repeat Wi-Fi password: '):
                print('Wi-Fi passwords differed. Re-enter the network details.'); continue
            wifi = dict(schema=1, ssid=ssid, password=secret, auth=args.wifi_auth, hidden=args.wifi_hidden)
            try:
                validate_wifi(wifi); break
            except ValueError as error:
                print(str(error))

    settings = build_config(args.disk_id, public_key, password_hash, args.keyboard, args.timezone, automation_key)
    write_installer_iso(base, output, settings, wifi)
    print(f"Installer ISO: {output}")
    print(f"Unattended install target: {args.disk_id or 'largest internal SSD, otherwise largest internal disk'}")
    if wifi is not None:
        print('Default boot: preconfigured Wi-Fi. Manual Wi-Fi recovery and Ethernet entries remain available. No network credentials were printed.')


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Build failed: {error}") from None
    except KeyboardInterrupt:
        raise SystemExit('Build cancelled. Existing images were not replaced; review any completed output in its protected location.') from None
