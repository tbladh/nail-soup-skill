# Architecture and decisions

Status: identity, human vault and account leases implemented. Workload-secret
delivery, agent operation grants and full production/recovery qualification remain separate.

## Deployment and ownership

One ASP.NET Core application, server-rendered UI, SQLite and persistent keys on
the existing SSD-backed platform. Modules: Identity, Application Registry, Vault,
Agent Grants, Operation Gateway and Audit. Explicit module boundaries permit later
process separation; sharing a process means a compromise can cross those boundaries.
Do not claim high availability from a single instance or a local volume.

Use ASP.NET Core Identity for human accounts/passkeys and OpenIddict for OIDC/OAuth.
Exact versions and the resolved licence inventory are in `docs/dependencies.md`
and `dependency-inventory.json`. OpenIddict is Apache-2.0; review all resolved
dependencies and runtime licensing when updating. Use framework
middleware, no custom protocol or cryptographic implementations.

```mermaid
flowchart LR
  People[Household and administrators] --> Identity[Identity and SSO]
  Identity --> Apps[Registered applications]
  People --> Vault[Shared vault UI/API]
  Services[Service identities] --> Vault
  Agents[Agent identities] --> Gate[Online grant and operation checks]
  Gate --> Targets[Allowlisted APIs and operations]
  Gate --> Vault
  Identity --> DB[(SQLite and protected keys)]
  Vault --> DB
  Gate --> DB
  DB --> Audit[Private audit and observability]
```

Example identity origin: `https://auth.apps.home.arpa`. Deployment supplies the
explicit origin; restricted enrollment does not activate general SSO. Keep cookies
host-only and bind passkeys to that exact identity origin.
Vault and administrative endpoints require authentication; network locality is
not authentication. Production HTTPS uses the existing trust chain.

## Identity and authorization

People, services and agents are distinct principal kinds. Application membership
is not platform administration. The explicit `cluster-administrator` platform
role has access to every shared vault record; elevation and assignment require
fresh human verification and audit. Application-specific roles stay in their
owning applications. The identity service owns trusted platform claims only.

Human login uses authorization code + PKCE. API access uses audience-restricted
OAuth tokens. Service authentication should prefer asymmetric credentials where
the client supports them. Client registration is administrator-controlled in v1.

Agent approval is a separate, revocable authorization lease, not merely a token
expiry. The gateway checks current principal state, approval interval, operation,
target, quotas and policy revision for every request. Token expiry cannot exceed
approval expiry. Require online token-entry validation locally or introspection
for protected remote APIs; offline JWT validation alone cannot deliver immediate
revocation. Fail closed on unavailable authorization state. No agent self-renewal.
Use UTC server time and monitor synchronization; cap/check streams and multi-step
work. Define outcomes for actions already in progress instead of claiming expiry
undoes side effects.

No bypass credentials are given to agents. Use narrowly scoped backend identities
for fixed operations. Prefer credential use inside the gateway over disclosure.
Once disclosed, a credential may remain usable until the target rotates/revokes it.

## Vault security and availability

Validated typed payloads with common encrypted metadata; see
[portable secrets](portable-secrets.md) and [data model](data-model.md). Encrypt
payloads and sensitive descriptive fields using authenticated envelope encryption:
random data keys, established AEAD implementation, unique nonces, record/version
binding as associated data, and versioned wrapped keys. Protect the wrapping key
outside the database; keep recovery material independently encrypted off-cluster.
Document key rotation/rewrapping and retiring keys only after retained versions and
backups no longer require them. Do not derive vault keys from an SSO session token.

The service can decrypt authorized records: this is not end-to-end/zero-knowledge
storage. Host root and application compromise are material risks. Never store
the only copy of the wrapping key, identity signing keys or recovery login inside
the vault they unlock. CA signing keys remain off-cluster.

Record an authorized reveal durably before returning plaintext. Deny secret
release or privileged mutation if its durable local audit cannot be committed;
LGTM forwarding failure alone need not block while the bounded local spool works.
For external operations, persist an attempt before dispatch and an outcome after;
unknown outcomes remain unknown and must be reconciled before unsafe retries.
Use idempotency keys and optimistic concurrency for grants/record changes.

## Evidence and sources

Store authoritative grants and audit events locally; export redacted structured
events and telemetry through the existing observability contract. No values,
credentials, request bodies or record titles in telemetry. No vault contents in
the Nexus or review-agent report. Expose aggregate coverage/failures only.

- [OpenIddict stacks and Apache-2.0 licence](https://openiddict.com/)
- [Token-entry validation and introspection](https://documentation.openiddict.com/configuration/token-storage.html)
- [OWASP secrets lifecycle, access, audit and recovery guidance](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)

The identity slice is described in `identity-development.md`; implemented human
vault behaviour and custody are in `vault.md`. Other modules above remain design
requirements, not claims of workload-secret delivery or agent operations.
