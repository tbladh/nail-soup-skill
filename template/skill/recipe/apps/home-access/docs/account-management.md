# Account management

Sign in at `/account/login`, then open Administration at `/admin`. A human
administrator can create household accounts and enable or disable other accounts.
Enrollment requires a sign-in within five minutes; use the explicit sign-in link
when that interval has elapsed. Password authentication is sufficient.

New household accounts receive no platform administrator role. The initial operator
is provisioned through the controller with an explicit subject, never by the first
visitor. Additional administrators and recovery remain controlled controller
operations. Fresh human administrators can create human or agent accounts and manage
their leases. Browser enrollment and lease renewal are denied to agent principals.

Choose a number of days starting now or an exact date/time with the datepicker.
The browser converts local time to UTC. Agents require a future deadline. Humans
may have a deadline or no end date; one permanent human recovery administrator must
remain. Renewal audits the change, revokes stored protocol tokens and invalidates
existing identity sessions. It does not grant application roles or extend a service's
independent permissions. Disabled accounts must be enabled separately.

Each human can change their own password from `/account`, supplying the current
password and confirming the replacement. Success revokes stored protocol tokens,
invalidates existing identity sessions and signs out the caller. Other applications
may retain their own sessions until their documented validation/logout boundary;
this is not a claim of immediate global logout.

Enrollment commits the account, household role and actor audit together. Password
changes commit credential updates, token revocation and audit together. Errors do
not echo submitted credentials. Account creation is not authorization for other
applications: their explicit membership and subject policies still apply.
