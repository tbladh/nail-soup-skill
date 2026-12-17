# Home Nexus

Nexus projects backend observations into a cluster overview, topology, service
links and operational worklist. Discovery establishes runtime membership; curated
technology explanations describe design and do not establish health.

Application source and manifests live under `apps/home-nexus/`. Read its application
instructions and testing guide. Platform integration lives under `bootstrap/nexus/`.
Select the inventory, origins, explicit operator subject, trust and persistent
state before deployment. Keep access-proxy, API and web ownership separate from
certificate downloads and unrelated services.

Discovery follows the application domain derived from the selected Nexus origin.
For example `https://home.apps.lab.test` selects `apps.lab.test`; no particular
`.arpa` suffix is required. An optional ordered `serviceDomains` list in the Nexus
access policy selects multiple domains and their URL preference. Deployment
validates these inputs and passes them to the backend. The ordinary default also
includes `.local` aliases; unrelated domains remain excluded from health probes.

Optional `config/nexus-site.json` (or `NEXUS_SITE_CONFIG`) supplies site-owned
technology names, explanations and HTTPS source links. It is not part of the
application defaults or distributable source. Resolver registrations are explicit;
missing registrations do not imply healthy standalone infrastructure. Configure the
optional reviewer model, gateway and Nexus origin explicitly in `config/nexus-review.json`.

## History and Operations reviews

Run `bootstrap/nexus/nexus-review.yml` after Nexus and its observer are ready.
Record the following booleans in site inventory so redeployments keep the choice.
Set `review_enable` and `nexus_review_enabled` both false for core only and both
true for private AI once its gateway is ready. The first controls the hourly host
timer, the second the Nexus display. An omitted timer setting preserves its
existing state. Disabling the timer leaves credentials intact. Revoke them at the
gateway when retiring the reviewer. Minute history runs in both profiles.

For private AI configure the model and HTTPS gateway above, trusted site CA,
scoped key provisioning and a model-specific token counter. Verify the context
budget on the actual backend. If these are unavailable, start collection and
keep the review pending until adapted and verified or explicitly excepted.
Use [installation verification](installation-verification.md#per-service-acceptance)
to check both outcomes after changes. Treat speculative release impacts as a
failed assessment and retain the original evidence.

With a configured backup disk, verify independent administration and recovery
before applying audit changes. The play checks `backup_filesystem_uuid` against
the mounted disk before changing K3s audit policy, which may restart the API.
Without that setting it leaves audit policy untouched. Record missing coverage
and any approved backup deferral. Preserve backup checks for other services.

Review every source-explorer entry before publication. Publish only source templates
and synthetic examples; never site configuration, rendered credentials or local
history. Verify authenticated access, rejected anonymous requests, live discovery,
stale-source behaviour and independent service redeployment after applying changes.
