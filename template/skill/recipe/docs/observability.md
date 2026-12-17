# Shared observability

The shared stack contains Loki, Mimir, Tempo and Grafana with persistent storage,
access restrictions and explicit retention. Host collectors forward only approved
sources. Applications own their instrumentation and dashboards; the platform owns
collectors, endpoints, access, retention and backup integration.

Select storage, ingress origins, credentials and enrolled collector addresses before
using `bootstrap/observability/observability.yml`. Network policy source addresses
come from the selected inventory. Never substitute addresses from another site.
Component update playbooks release one service independently.

For Home Access sign-in, follow [Grafana SSO](../bootstrap/observability/grafana-sso.md).
Review exact human subjects and application roles, preserve native emergency
access, verify issuer CA trust for both OAuth and signing-key retrieval, and test
existing sessions after admission or identity-state changes. A working login
does not establish lease/disable/revocation bounds. Ingress configuration alone
does not establish SSO.

`bootstrap/observability/observability-verify.py` checks actual telemetry arrival
against inventory-derived expected nodes. A successful scrape is not evidence that
logs and traces arrived. Generate a known synthetic request and find its log, metric
and trace through the configured endpoints. See [the application contract](application-observability.md).

Keep raw logs private. Verify encrypted snapshots and restoration, not merely backup
job exit status. Storage colocated with the cluster is a shared failure domain.
