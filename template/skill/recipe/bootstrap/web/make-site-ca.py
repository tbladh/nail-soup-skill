#!/usr/bin/env python3
"""Issue site HTTPS certificates using a local encrypted CA key."""

import argparse
import hashlib
import getpass
import os
from pathlib import Path
import plistlib
import secrets
import subprocess
import sys
import tempfile
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'controller'))

from controller_secrets import CA_DIR, get_password, protected_path, set_password


ROOT_NAME = "Nail Soup Site CA"
SITE_ALIAS_HOSTNAMES = ("ca.local", "nail-soup-demo.local", "home.local", "headlamp.local")


def openssl(*args, password=None):
    result = subprocess.run(["openssl", *args], input=password, capture_output=True)
    if result.returncode:
        raise SystemExit(result.stderr.decode().strip())
    return result.stdout


def get_ca_password(root_exists, interactive=False):
    if interactive:
        if not sys.stdin.isatty():
            raise SystemExit('Open a protected interactive terminal for the CA signing-key passphrase.')
        password = getpass.getpass('CA signing-key passphrase: ')
        if not password or (not root_exists and len(password) < 16):
            raise SystemExit('Enter the existing CA passphrase, or choose at least 16 characters for a new CA.')
        if not root_exists and password != getpass.getpass('Repeat CA signing-key passphrase: '):
            raise SystemExit('Passphrases differ; no CA was created.')
        return (password + '\n').encode('utf-8')
    try:
        password = get_password("ca-signing")
        if password is None:
            if root_exists:
                raise ValueError("Restore the passphrase for the existing CA key before issuing certificates.")
            password = secrets.token_urlsafe(36)
            set_password("ca-signing", password)
        return (password + "\n").encode("utf-8")
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        raise SystemExit(str(error)) from None


def iphone_profile(der, fingerprint):
    root_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, fingerprint + "/root")).upper()
    profile_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, fingerprint)).upper()
    return plistlib.dumps({
        "PayloadType": "Configuration",
        "PayloadVersion": 1,
        "PayloadIdentifier": "local.nail-soup.site-ca",
        "PayloadUUID": profile_id,
        "PayloadDisplayName": ROOT_NAME,
        "PayloadDescription": "Install the Nail Soup Site root certificate.",
        "PayloadContent": [{
            "PayloadType": "com.apple.security.root",
            "PayloadVersion": 1,
            "PayloadIdentifier": "local.nail-soup.site-ca.root",
            "PayloadUUID": root_id,
            "PayloadDisplayName": ROOT_NAME,
            "PayloadCertificateFileName": "root-ca.cer",
            "PayloadContent": der,
        }],
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=CA_DIR)
    parser.add_argument("--apps-domain", help="Also cover this application domain and its wildcard")
    parser.add_argument('--interactive-ca', action='store_true', help='Unlock directly in a protected terminal instead of using an OS credential store')
    parser.add_argument('--create-ca', action='store_true', help='Explicitly create a new CA for a new installation; refuses existing CA material')
    args = parser.parse_args()
    hostnames = list(SITE_ALIAS_HOSTNAMES)
    if args.apps_domain:
        import re
        if len(args.apps_domain) > 248 or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?", args.apps_domain):
            parser.error('Use an explicit lowercase DNS domain, such as apps.example.home.arpa or apps.example.test.')
        hostnames = [args.apps_domain, '*.' + args.apps_domain]
    try:
        output = protected_path(args.directory)
    except ValueError as error:
        parser.error(str(error))

    os.umask(0o077)
    output.mkdir(parents=True, exist_ok=True)
    if output.stat().st_mode & 0o077:
        parser.error("The certificate directory must be private (mode 0700)")
    ca, ca_key = output / "root-ca.crt", output / "root-ca-key.pem"
    if args.create_ca and (ca.exists() or ca_key.exists()):
        parser.error('CA material already exists. Renew using it; --create-ca never replaces an authority.')
    # Ordinary web renewal must retain names introduced by application enrollment.
    if (output / "tls.crt").exists():
        import re
        existing_sans = openssl("x509", "-in", output / "tls.crt", "-noout", "-ext", "subjectAltName").decode()
        hostnames = list(dict.fromkeys(hostnames + re.findall(r"DNS:([*a-zA-Z0-9.-]+)", existing_sans)))
    if args.apps_domain and not (ca.exists() and ca_key.exists()) and not args.create_ca:
        parser.error('Restore the existing CA, or use --create-ca only for a new installation.')
    if ca.exists() != ca_key.exists():
        parser.error("Restore both parts of the existing CA before issuing a certificate")

    password = get_ca_password(ca.exists(), args.interactive_ca)
    with tempfile.TemporaryDirectory(dir=output) as temp:
        work = Path(temp)
        if not ca.exists():
            openssl(
                "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
                "-sha256", "-days", "1825", "-subj", f"/CN={ROOT_NAME}",
                "-addext", "basicConstraints=critical,CA:TRUE,pathlen:0",
                "-addext", "keyUsage=critical,keyCertSign,cRLSign",
                "-addext", "subjectKeyIdentifier=hash",
                "-passout", "stdin", "-keyout", work / ca_key.name, "-out", work / ca.name,
                password=password,
            )
            (work / ca_key.name).replace(ca_key)
            (work / ca.name).replace(ca)

        extensions = work / "leaf.ext"
        extensions.write_text(
            "basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\n"
            "subjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid:always\n"
            "extendedKeyUsage=serverAuth\nsubjectAltName=" + ",".join(f"DNS:{host}" for host in hostnames) + "\n"
        )
        openssl(
            "req", "-new", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-noenc",
            "-subj", '/CN=' + hostnames[0], "-out", work / "tls.csr", "-keyout", work / "tls.key",
        )
        openssl(
            "x509", "-req", "-in", work / "tls.csr", "-CA", ca, "-CAkey", ca_key, "-passin", "stdin",
            "-set_serial", "0x" + secrets.token_hex(16), "-sha256", "-days", "90",
            "-extfile", extensions, "-out", work / "tls.crt", password=password,
        )
        for hostname in hostnames:
            hostname = hostname.replace("*.", "wildcard-check.")
            openssl("verify", "-x509_strict", "-CAfile", ca, "-verify_hostname", hostname, work / "tls.crt")
        der = openssl("x509", "-in", ca, "-outform", "DER")
        fingerprint = hashlib.sha256(der).digest().hex(":").upper()
        (work / "root-ca.cer").write_bytes(der)
        (work / "root-ca.mobileconfig").write_bytes(iphone_profile(der, fingerprint))
        (work / "fingerprint.txt").write_text(fingerprint + "\n")
        for name in ("root-ca.cer", "root-ca.mobileconfig", "fingerprint.txt", "tls.crt", "tls.key"):
            (work / name).replace(output / name)

    print(f"Root CA SHA-256 fingerprint: {fingerprint}")


if __name__ == "__main__":
    main()
