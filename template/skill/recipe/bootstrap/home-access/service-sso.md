# Service sign-in and authorization

## Expected experience

The operator signs into Home Access and follows selected service links from Nexus.
Each protected service accepts that identity with its intended application rights,
opens a useful starting view and can be recovered independently of SSO. A new
application user may have different preferences from an older local account; that
does not imply different dashboards or data. Explain the effective role and shared
starting view before handing over the service.

SSO authenticates a person; it does not grant every person the same permissions.
Keep issuer/subject identity, application admission, application role and target
resource authorization explicit. Retain scoped API credentials for noninteractive
consumers rather than routing them through browser login.

## Choose the integration for each service

Inventory the selected installation's actual workloads, routes and authentication
configuration. Distinguish an installed provider, a working callback and verified
authorization/session behaviour. Do not copy another site's status or mark an
optional service complete because the upstream product supports OIDC.

| Component | Integration and boundary |
| --- | --- |
| Home Access identity and vault | Identity provider and human vault, using its own password/passkey sessions and record grants. Password login suffices; passkeys are optional. A vault grant is separate from application admission. |
| Home Nexus | OIDC-aware proxy with exact admitted subject; protect UI, assets and observation APIs. Keep the upstream private and strip untrusted identity headers. Follow its application authentication runbook. |
| Grafana | Native confidential OIDC with PKCE, explicit human subject-to-organization-role map, valid signing-key trust and independent native recovery. Follow [Grafana SSO](../observability/grafana-sso.md). |
| Headlamp | Native OIDC plus Kubernetes API issuer/audience/subject trust and explicit Kubernetes RBAC. Both layers must work. Follow [Headlamp](../headlamp/README.md). |
| Open WebUI, when selected | Prefer its native OIDC integration. Verify the pinned version's required claims, existing-account linking, signup/admission and application-specific role mapping before enabling it. An empty provider list is not SSO. Never promote the first SSO visitor or automatically merge by email. |
| LiteLLM administration, when selected | Check the pinned version and license: upstream documents native SSO as an Enterprise feature. Agree that dependency before promising it. A protective proxy alone does not establish a LiteLLM user/session or replace API keys, team policy or budgets. Keep machine API authentication separate. |
| Loki, Mimir, Tempo, collectors, databases and model runtimes | Internal service protocols, workload credentials and network restrictions. Grafana provides human access to telemetry. Do not expose backend ports or add browser redirects to make these appear SSO-enabled. |
| Kiwix or other read-only reference, when selected | Agree LAN-readable content versus a protected reader. Use an OIDC proxy only when access control is wanted and its upstream cannot be reached around the proxy. Content serving does not need cluster-administrator rights. |
| Public CA download and bootstrap diagnostics | Public certificate retrieval may need to work before identity enrollment; never serve signing keys. Keep diagnostic exposure intentional and do not forward authenticated sessions into a header-reflecting demo. |
| Independent applications | Evaluate their own authentication contract and repository owner. Access to the cluster or Nexus does not automatically integrate their users, remote hosting or APIs. |

For upstream options, see [Open WebUI SSO](https://docs.openwebui.com/features/authentication-access/auth/sso/),
[LiteLLM SSO](https://docs.litellm.ai/docs/proxy/admin_ui_sso) and
[Headlamp OIDC](https://headlamp.dev/docs/latest/installation/in-cluster/oidc/).
Review current support/licensing for the pinned release before deployment.

## Sequence and safeguards

1. Preview each service's URL, useful first screen, authorized people/roles,
   retained recovery route, and any paid dependency or API ownership change.
2. Verify independent controller access, identity/state recovery, trusted issuer
   discovery and existing user identities before registering clients. Keep exact
   callbacks, client credentials and public CA with their owning configuration.
3. Configure one consumer at a time through its maintained owner. Validate TLS for
   discovery, token, UserInfo and JWKS connections separately. An OAuth-specific
   CA setting may not configure a signing-key fetcher's separate trust pool. Do not
   disable signature verification or TLS validation to fix that failure.
4. Preserve an existing gate until the new backend is ready. For Headlamp, verify
   Kubernetes trusts the same issuer/audience and only the intended subjects have
   resource rights. Never substitute a shared privileged service account for a
   failed user-token flow. API trust changes may restart a single control plane:
   use its snapshot/rollback procedure and preview the interruption.
5. Test a clean private-browser flow instead of relying on an old application
   session. Confirm issuer, callback, resulting subject, effective role and real
   task, followed by the shared [acceptance checks](../../docs/installation-verification.md#shared-sign-in-checks).
6. Explain native recovery accounts and their independent lifecycle. Identity
   disable/lease changes do not revoke those separate accounts. Test existing
   consumer sessions and measure revocation delays; configuration alone is not
   evidence of refresh, expiry or logout propagation.

## Grafana starting views

Provision dashboards and data sources before setting a shared starting view. The
recipe establishes the existing `nail-soup` dashboard UID as the organization home
when no home dashboard has been selected; the UID is a component identifier, not
the required name of the operator's repository. Existing organization choices and
personal preferences are preserved. Normal Grafana provisioning and SSO checks
maintain this default without changing the dashboard, theme or timezone.

Grafana resolves a personal home choice before a team choice and an organization
choice; server settings provide a further fallback. Therefore an organization
default is not a forced redirect for every user. For multiple organizations, select
and authorize a suitable dashboard in each one. A default grants no extra data
access. Do not erase preferences or copy sessions to make new users resemble an
older administrator account.

If the first screen differs, compare the direct dashboard UID, organization,
effective role, data-source permissions and preference inheritance. Compare
provisioned content before changing it. In Grafana, an organization administrator
can select **Administration → General → Default preferences → Home Dashboard**;
users can retain or clear their personal override. See
[Grafana preferences](https://grafana.com/docs/grafana/latest/administration/organization-preferences/).
