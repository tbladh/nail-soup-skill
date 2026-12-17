"""Apply first-boot settings to the installed system before leaving the installer."""

import argparse
import json
from pathlib import Path
import re
import subprocess

import yaml


def configure_ethernet(target, interfaces):
    configured = yaml.safe_load(subprocess.check_output(
        ["netplan", "get", "--root-dir", target, "ethernets"], text=True
    )) or {}
    overrides = {}
    for link in interfaces.iterdir():
        if not link.name.startswith(("en", "eth")) or not (link / "device").exists():
            continue
        # A Wi-Fi install can leave the wired NIC defined without any address source.
        config_id = next(
            (name for name, config in configured.items() if config.get("set-name") == link.name),
            link.name,
        )
        current = configured.get(config_id, {})
        settings = {}
        if "dhcp4" not in current and not current.get("addresses"):
            settings["dhcp4"] = True
        if (link / "operstate").read_text().strip() in ("down", "lowerlayerdown", "dormant"):
            settings["optional"] = True
        if settings:
            overrides[config_id] = settings

    if overrides:
        path = target / "etc/netplan/90-nail-soup-optional-ethernet.yaml"
        path.write_text(json.dumps({"network": {"version": 2, "ethernets": overrides}}, indent=2) + "\n")
        path.chmod(0o600)
        subprocess.run(["netplan", "generate", "--root-dir", target], check=True)


def enroll_automation(target, public_key):
    if not re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/=]+(?:[ \t]+[^\r\n]*)?", public_key):
        raise ValueError("Expected one Ed25519 automation public key")

    user = "infra-automation"
    home = f"/home/{user}"
    prefix = ["chroot", target]
    account = subprocess.run([*prefix, "getent", "passwd", user], stdout=subprocess.DEVNULL)
    if account.returncode == 2:
        subprocess.run([*prefix, "useradd", "--system", "--user-group", "--create-home", "--home-dir", home, "--shell", "/bin/bash", user], check=True)
    else:
        account.check_returncode()

    subprocess.run([*prefix, "install", "-d", "-m", "0700", "-o", user, "-g", user, f"{home}/.ssh"], check=True)
    authorized = f"{home}/.ssh/authorized_keys"
    file = target / authorized.lstrip("/")
    file.write_text(f"no-agent-forwarding,no-port-forwarding,no-X11-forwarding,no-user-rc {public_key}\n")
    file.chmod(0o600)
    subprocess.run([*prefix, "chown", f"{user}:{user}", authorized], check=True)

    policy_path = "/etc/sudoers.d/.nail-soup-automation"
    policy = target / policy_path.lstrip("/")
    policy.write_text(f"{user} ALL=(root) NOPASSWD: ALL\n")
    policy.chmod(0o440)
    subprocess.run([*prefix, "visudo", "-cf", policy_path], check=True)
    policy.replace(policy.with_name(user))


def protect_network_files(target, live_logs=Path('/var/log/installer')):
    for path in (target / 'etc/netplan').glob('*.yaml'):
        if not path.is_symlink():
            path.chmod(0o600)
    for path in (live_logs, target / 'var/log/installer'):
        if not path.is_symlink():
            path.mkdir(parents=True, exist_ok=True, mode=0o700)
            path.chmod(0o700)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--automation-public-key")
    args = parser.parse_args()
    target = Path("/target")
    configure_ethernet(target, Path("/sys/class/net"))
    protect_network_files(target)
    if args.automation_public_key:
        enroll_automation(target, args.automation_public_key)


if __name__ == "__main__":
    main()
