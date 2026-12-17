# LAN names and trust

Choose a private application zone, ingress address, primary resolver and optional
independent secondary resolver in site configuration. The router may provide DHCP;
resolver deployment does not authorize changing router or DHCP settings.

Use `bootstrap/dns/lan-dns.yml` with an explicitly selected inventory. Keep host
resolver settings and Kubernetes CoreDNS ownership separate. Configure secondary
resolvers with the same private records and independent public upstreams; a public
secondary cannot resolve private application names.

Use `bootstrap/web/make-site-ca.py` and the owning ingress/trust playbooks for
certificate enrollment. Keep signing keys off-cluster. Verify fingerprints through
an independent trusted channel and check certificate names, renewal and recovery.

Test direct private/public DNS, UDP and TCP, negative answers and trusted HTTPS
before adopting router DNS settings. Preserve previous settings for rollback and
verify client behaviour after adoption. Host-local multicast names may coexist
according to the selected site's naming policy. See [secondary DNS](pi-backup-dns.md).
