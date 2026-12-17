# Shared web access and certificates

Own shared ingress/TLS and the independent CA download service. Site trust, the demonstration route, Nexus and Headlamp have independent release entry points.

Follow [the owning runbook](../../docs/ca-downloads.md) for prerequisites, inputs, retry
behaviour, verification and recovery. Commands run from the repository root; choose
the intended inventory explicitly. [Bootstrap index](../README.md).

## Create or renew a CA

For a new site's CA on a headless controller, choose a private output directory
and explicit application domain, then run in a protected interactive terminal:

```bash
python3 bootstrap/web/make-site-ca.py --directory /protected/site-ca \
  --apps-domain apps.example.test --create-ca --interactive-ca
```

For a new CA, enter a distinct signing-key passphrase of at least 16 characters,
then confirm it. Renewal requests the existing key's passphrase. The key stays
encrypted; no OS keyring is assumed in this mode. Retain the
encrypted root key and public certificate independently, and its passphrase
separately. Only the leaf key/certificate belong on the cluster. `--create-ca`
refuses existing CA material. For renewal, omit that flag and unlock the same key;
existing certificate names are retained. The default OS-store path remains
available for configured macOS/Windows/WSL controllers. Partial CA state must be
recovered, not overwritten with a new authority. Application DNS and ingress
accept an explicit valid DNS suffix; `home.arpa` is not mandatory.

Supply the same domain and CA directory explicitly when applying ingress:

```bash
ansible-playbook -i INVENTORY bootstrap/web/apps-ingress.yml \
  -e apps_domain=apps.example.test -e apps_ca_dir=/protected/site-ca
```

Pass the same `apps_domain` as an extra variable to the DNS playbook when that
resolver profile is selected. An inventory value alone does not override a
playbook's default. Review the intended inventory, interface and subnet
before changing DNS; the certificate command alone does not configure resolution.

Run `python3 bootstrap/web/test_site_ca.py` under Linux/OpenSSL for synthetic
creation, renewal, trust/name checks and wrong-password/authority preservation.

## Maintained files

- [apps-ingress.yml](apps-ingress.yml)
- [ca-downloads.yaml.j2](ca-downloads.yaml.j2)
- [ca-downloads.yml](ca-downloads.yml)
- [make-site-ca.py](make-site-ca.py)
- [demo-app.yaml.j2](demo-app.yaml.j2)
- [site-trust.html.j2](site-trust.html.j2)
- [site-trust.yaml.j2](site-trust.yaml.j2)
- [site-trust.yml](site-trust.yml)
- [site-web.conf](site-web.conf)
- [demo.yml](demo.yml)
- [web-isolation-verify.py](web-isolation-verify.py)
- [web-isolation-verify.yml](web-isolation-verify.yml)
