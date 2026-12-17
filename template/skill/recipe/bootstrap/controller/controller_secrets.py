"""Access the administration computer's managed credential store."""

import json
import os
import re
from pathlib import Path
import subprocess
import sys


ITEMS = {
    "headlamp": "nail-soup-headlamp",
    "backup": "nail-soup-backups",
    "ca-signing": "platform-system-ca",
    "automation-ssh": "nail-soup-automation-ssh",
}
SECURITY = "/usr/bin/security"
WINDOWS_ACCOUNT = "nail-soup"
ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / ".local"
CA_DIR = CONFIG / "site-ca"


def site_identity():
    """Resolve the stable, non-secret identity of this operator repository."""
    path = ROOT / "site-identity.json"
    if (ROOT / ".site-creation-incomplete").exists() or path.is_symlink() or not path.is_file():
        raise ValueError("Restore the tracked site-identity.json before accessing credentials.")
    identity = json.loads(path.read_text(encoding="utf-8"))
    if (ROOT / ".git").exists():
        tracked = subprocess.run(["git", "-C", str(ROOT), "show", ":site-identity.json"],
                                 capture_output=True)
        if tracked.returncode or json.loads(tracked.stdout) != identity:
            raise ValueError("Site identity differs from Git. Restore the original identity before credential access.")
    if not isinstance(identity, dict) or identity.get("schema") != 1:
        raise ValueError("Invalid site identity schema.")
    namespace = identity.get("credentialNamespace")
    site = identity.get("siteName")
    if not isinstance(namespace, str) or not re.fullmatch("[0-9a-f]{32}", namespace):
        raise ValueError("Invalid credential namespace.")
    if not isinstance(site, str) or not re.fullmatch("[a-z][a-z0-9-]{1,62}", site):
        raise ValueError("Invalid site name.")
    legacy = identity.get("legacyControllerEntries", [])
    if not isinstance(legacy, list) or any(entry not in ITEMS for entry in legacy):
        raise ValueError("Invalid legacy credential mapping.")
    if legacy and (ROOT / ".recipe-origin.json").exists():
        raise ValueError("Generated sites require isolated credentials.")
    return identity


def credential_prefix(site=None, *, controller_item=None):
    identity = site_identity()
    if site is not None and site != identity["siteName"]:
        raise ValueError("The selected site does not match this repository.")
    if controller_item in identity.get("legacyControllerEntries", []):
        return ""
    return "nail-soup/" + identity["credentialNamespace"] + "/"


def credential_service(name):
    if name not in {*ITEMS, "bootstrap-ssh"}:
        raise ValueError("Unknown controller credential.")
    prefix = credential_prefix(controller_item=name)
    return prefix + "controller/" + name if prefix else ITEMS[name]


def protected_path(path):
    path = path.expanduser().absolute()
    resolved = path.resolve()
    if path != resolved and path.is_relative_to(CONFIG):
        raise ValueError("Keep controller files under .local without symlinks.")
    if resolved.is_relative_to(ROOT) and not resolved.is_relative_to(CONFIG):
        raise ValueError("Use the ignored .local directory for controller files in this repository.")
    return resolved


def managed_keyring():
    try:
        if sys.platform == "linux":
            from keyring.backends.SecretService import Keyring
            return Keyring()
        from keyring.backends.Windows import WinVaultKeyring
        return WinVaultKeyring()
    except ImportError:
        raise ValueError("Install Python keyring with the controller's Windows or Secret Service backend.") from None


def uses_local_keyring():
    return sys.platform == "win32" or (sys.platform == "linux" and not os.environ.get("WSL_DISTRO_NAME"))


def windows_python():
    return os.environ.get("NAIL_SOUP_WINDOWS_PYTHON") or "python.exe"


def windows_bridge(action, name, service, data=None):
    if not os.environ.get("WSL_DISTRO_NAME"):
        raise ValueError(
            "The Windows credential bridge requires WSL.")
    path = subprocess.check_output(["wslpath", "-w", str(Path(__file__).resolve())], text=True).strip()
    return subprocess.run([windows_python(), path, action, name, service], input=data, capture_output=True)


def get_password(name):
    service = credential_service(name)
    if uses_local_keyring():
        return managed_keyring().get_password(service, WINDOWS_ACCOUNT)
    if sys.platform != "darwin":
        result = windows_bridge("read", name, service)
        if result.returncode == 4:
            return None
        if result.returncode:
            raise ValueError(f"Unable to read the {name} entry via Windows Credential Manager.")
        return result.stdout.decode("utf-8")

    result = subprocess.run(
        [SECURITY, "find-generic-password", "-a", str(os.getuid()), "-s", service, "-g"],
        capture_output=True,
    )
    if result.returncode == 44:
        return None
    if result.returncode:
        raise ValueError(f"Unable to read Keychain entry {service}. Check that Keychain is unlocked.")
    # Unlike -w, -g distinguishes hexadecimal from a quoted password.
    value = next((line[10:] for line in result.stderr.splitlines() if line.startswith(b"password: ")), b"")
    try:
        if value.startswith(b"0x"):
            return bytes.fromhex(value[2:].split(None, 1)[0].decode("ascii")).decode("utf-8")
        if value.startswith(b'"') and value.endswith(b'"'):
            return value[1:-1].decode("utf-8")
    except (UnicodeError, IndexError, ValueError):
        pass
    raise ValueError(f"Keychain entry {service} is not a text password.")


def set_password(name, password, replace=False):
    service = credential_service(name)
    if uses_local_keyring():
        if not replace and get_password(name) is not None:
            raise ValueError(f"Credential already exists: {name}.")
        managed_keyring().set_password(service, WINDOWS_ACCOUNT, password)
    elif sys.platform == "darwin":
        # Hex encoding and security's stdin keep passwords out of argv.
        options = "-U " if replace else ""
        trusted_app = "" if replace else f" -T {SECURITY}"
        command = (
            f"add-generic-password {options}-a {os.getuid()} -s {service} "
            f"-X {password.encode('utf-8').hex()}{trusted_app}\n"
        )
        result = subprocess.run([SECURITY, "-i"], input=command, text=True, capture_output=True)
        if result.returncode:
            raise ValueError(f"Could not write Keychain entry {service}.")
    else:
        action = "replace" if replace else "write"
        if windows_bridge(action, name, service, password.encode("utf-8")).returncode:
            raise ValueError(f"Could not write the {name} entry via Windows Credential Manager.")
    if get_password(name) != password:
        raise ValueError(f"Could not verify the saved credential: {name}.")


def copy_password(password):
    if sys.platform == "darwin":
        subprocess.run(["/usr/bin/pbcopy"], input=password.encode("utf-8"), check=True)
    elif sys.platform == "win32" or os.environ.get("WSL_DISTRO_NAME"):
        command = (
            "[Console]::InputEncoding = [System.Text.Encoding]::UTF8; "
            "Set-Clipboard -Value ([Console]::In.ReadToEnd())"
        )
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                       input=password.encode("utf-8"), check=True)
    else:
        raise ValueError("Clipboard retrieval requires Mac or Windows.")


def main():
    if len(sys.argv) not in (3, 4) or sys.argv[2] not in {*ITEMS, "bootstrap-ssh"}:
        raise SystemExit("Supply a supported action and managed credential name.")
    _, action, name = sys.argv[:3]
    try:
        if len(sys.argv) == 4 and sys.argv[3] != credential_service(name):
            raise ValueError("WSL and Windows resolved different credential identities.")
        if action == "read" and not sys.stdout.isatty():
            password = get_password(name)
            if password is None:
                raise SystemExit(4)
            sys.stdout.buffer.write(password.encode("utf-8"))
        elif action in ("write", "replace") and not sys.stdin.isatty():
            password = sys.stdin.buffer.read().decode("utf-8")
            if not password:
                raise ValueError("Empty managed credentials are invalid.")
            set_password(name, password, replace=action == "replace")
        else:
            raise ValueError("Use the password bundle CLI for interactive access.")
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        raise SystemExit(f"Managed credentials: {error}") from None


if __name__ == "__main__":
    main()
