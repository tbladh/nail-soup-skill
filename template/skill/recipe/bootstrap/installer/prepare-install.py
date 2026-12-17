"""Choose a disk and unique hostname inside Ubuntu's live installer."""

import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import argparse
from installer_network import wifi_network


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def eligible_disks(disks, installer_disks):
    return [
        disk for disk in disks
        if disk["type"] == "disk" and disk["size"] > 0
        and not disk["ro"] and not disk["rm"] and disk["tran"] != "usb"
        and disk["path"] not in installer_disks
    ]
def select_disk(disks, installer_disks):
    eligible = eligible_disks(disks, installer_disks)
    if not eligible:
        raise SystemExit("No writable internal disk found for autoinstall")
    return min(eligible, key=lambda disk: (disk["rota"], -disk["size"], disk["path"]))["path"]


def select_serial(disks, installer_disks, serial, properties):
    matches = [disk['path'] for disk in eligible_disks(disks, installer_disks) if properties(disk['path']).get('ID_SERIAL') == serial]
    if len(matches) != 1:
        raise SystemExit('The approved serial does not uniquely identify an eligible internal disk. Review the actual disks; no install target selected.')
    return matches[0]


def prepare_wifi():
    if shutil.which("wpa_supplicant"):
        return

    packages = []
    pool = Path("/cdrom/pool/main")
    for pattern in ("p/pcsc-lite/libpcsclite1_*_amd64.deb", "w/wpa/wpasupplicant_*_amd64.deb"):
        matches = list(pool.glob(pattern))
        if len(matches) != 1:
            raise SystemExit(f"Expected one bundled Wi-Fi support package matching {pattern}")
        packages.append(matches[0])

    # Subiquity can omit the wireless row when support finishes loading after its first network screen.
    print("Preparing Wi-Fi support from the USB before opening network setup…", flush=True)
    subprocess.run(
        ["dpkg", "--force-confold", "-i", *packages],
        env={**os.environ, "DEBIAN_FRONTEND": "noninteractive"},
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wifi-seed', type=Path)
    args = parser.parse_args()
    subprocess.run(["udevadm", "settle"], check=True)
    source = command("findmnt", "-nro", "SOURCE", "--mountpoint", "/cdrom")
    installer_disks = set(command("lsblk", "-srno", "PATH", source).splitlines())
    config = Path("/autoinstall.yaml")
    settings = json.loads(config.read_text())
    install = settings["autoinstall"]
    if args.wifi_seed or "network" in install.get("interactive-sections", []):
        prepare_wifi()
    if args.wifi_seed:
        subprocess.run(['udevadm', 'settle'], check=True)
        try:
            install['network'] = wifi_network(json.loads(args.wifi_seed.read_text()), Path('/sys/class/net'))
        except ValueError as error:
            raise SystemExit(str(error)) from None
    layout = install["storage"]["layout"]
    disks = json.loads(command("lsblk", "-Jbd", "-o", "PATH,TYPE,SIZE,RO,RM,ROTA,TRAN"))
    if layout["match"].get("path") == "/dev/nail-soup-auto-target":
        layout["match"] = {"path": select_disk(disks["blockdevices"], installer_disks)}
    elif 'serial' in layout['match']:
        def properties(path):
            return dict(line.split('=', 1) for line in command('udevadm', 'info', '--query=property', '--name', path).splitlines() if '=' in line)
        layout['match'] = {'path': select_serial(disks['blockdevices'], installer_disks, layout['match']['serial'], properties)}
    install["identity"]["hostname"] = f"home-{secrets.token_hex(4)}"
    config.write_text(json.dumps(settings, indent=2) + "\n")
    config.chmod(0o600)
    print(f"Installing {install['identity']['hostname']} on {layout['match']}", flush=True)


if __name__ == "__main__":
    main()
