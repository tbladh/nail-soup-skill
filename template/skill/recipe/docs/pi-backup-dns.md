# Standalone backup DNS

Use a separately designated Raspberry Pi with compatible arm64 Ubuntu media.
This host provides DNS independently of Kubernetes; do not enroll it as a node.
Select its hostname, reserved address, Wi-Fi country, timezone and trust pins.
Keep Wi-Fi credentials and bootstrap identity records in protected storage.

Run `bootstrap/dns/pi-dns-prepare.py collect` in the operator's terminal, then
`bootstrap/dns/pi-dns-prepare.py seed --hostname <selected-hostname> --timezone <zone>`.
Inspect the image and removable-device guards before writing the designated card.
After authenticated enrollment, rotate the temporary host identity with
`bootstrap/dns/pi-dns-handoff.py <address> --hostname <selected-hostname>`.
Verify independent permanent SSH/sudo access before retiring bootstrap access.

Configure the resolver with the selected inventory and `bootstrap/dns/lan-dns.yml`.
Use `bootstrap/dns/pi-dns-status.yml` for a narrowly restricted status endpoint.
Register the selected resolver explicitly in site configuration. Verify private
and public queries over UDP/TCP, reboot recovery and independent upstreams before
router adoption. DNS redundancy does not establish ingress or control-plane redundancy.
