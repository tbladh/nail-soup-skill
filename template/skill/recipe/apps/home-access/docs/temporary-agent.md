# Time-bounded administrator identity

An explicitly approved temporary administrator can use a dedicated agent subject.
This is separate from the human operator and the independent SSH/sudo controller.
It is not the future scoped operation gateway or confinement of a host administrator.

Configure `HomeAccess:AgentSubject` and `HomeAccess:AgentExpiresAt` together. The
deadline is an absolute UTC instant, not a duration recomputed on restart. A missing
or invalid deadline fails configuration. Provision only through controller operation
`enroll-agent`, with an exact subject, username and protected `--secret-file`/stdin.
No registration page can create the account. Its principal is marked `ha:kind=agent`.
Kind and absolute expiry are stored transactionally in Identity user claims as
well as the controller policy. Missing or mismatched policy locks the agent; it
cannot silently become a human account if deployment settings are omitted.

The deadline is checked during password/passkey authentication, cookie validation,
code authorization, token exchange/refresh, UserInfo and account administration.
Cookie, access-token, ID-token, code and refresh lifetimes are capped at that same
deadline. Expiry locks access even if a cleanup job never runs; the account remains
in the audit/history. The account page and administrator table show effective active
state, principal kind and expiry. Enabling the account does not extend its deadline.
The agent cannot remove the final active human administrator or add passkeys.

The Nexus policy may additionally list `agentSubject` and `agentExpiresAt`. Its exact
subject allowlist grants that account the application views; the issuer remains the
authority for expiry. `bootstrap/nexus/nexus-sso.py` generates a strong agent password in
the root-only recovery file, passes it over protected stdin and never projects it
into the proxy container. Recovery backup verifies the encrypted file. The helper
refuses an unapproved expiry change and limits initial enrollment to 30 days.

Extending or replacing the lease requires explicit human approval, a controller
policy change and deliberate session/token revocation. No periodic process renews
it. Existing root SSH/sudo credentials are independent and are not restricted by
this web identity's expiry; retain that distinction in operational reporting.
