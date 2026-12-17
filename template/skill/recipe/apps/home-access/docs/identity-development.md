# Local identity setup and recovery

Run local development on loopback with identity disabled by default. For LAN
operation, follow [deployment](deployment.md) and [operations](operations.md).
Verify authentication, authorization and independent recovery before storing real
records or connecting relying applications.

## Prerequisites and explicit configuration

Run the app-local SDK setup and checks from the application directory:

```bash
python tools/setup-dotnet.py
python tools/check.py --audit
```

The installer verifies the committed SHA-512 artifact pins. It does not update
system .NET. Reuse/update these pins and `global.json` together when servicing the
runtime. EF design dependencies are isolated in `tools/HomeAccess.Design`.

Choose a dedicated empty protected state directory, an exact HTTPS origin and
explicit subject UUIDs. Example PowerShell configuration for this machine's local
development only (substitute your own paths, origin and UUIDs):

```powershell
$env:HomeAccess__IdentityEnabled = 'true'
$env:HomeAccess__PublicOrigin = 'https://localhost:5188'
$env:HomeAccess__DataDirectory = Join-Path (Get-Location) '.local/identity'
python tools/run.py --operation initialize
python tools/run.py --operation bootstrap-operator --subject '<operator-uuid>'
python tools/run.py --urls https://localhost:5188
```

`initialize` creates owner-restricted directories, private signing/encryption keys
and explicit schema migrations; it creates no accounts. It rejects a nonempty
unrecognized directory and will not regenerate missing keys for an existing database.
It is safe to retry after ordinary interruption; missing recovery keys require restore.
Key rotation is not automatic: existing keys are preserved and expired keys fail closed.

`bootstrap-operator` requires a protected interactive terminal. It prompts for the
username and offers E for hidden entry with confirmation or G for immediate
private display of a generated master password. Save it before pressing Enter.
The exact subject comes from the explicit UUID argument, not an email
or the first HTTP visitor. Another bootstrap is rejected once administration exists.
Escape cancels password entry; failures report the step without printing a password.

The HTTPS listener requires a separately configured developer TLS certificate.
Follow the platform/.NET development trust procedure deliberately; this application
does not issue, replace or automatically trust a home CA. Use the exact configured
origin: other schemes, hosts and ports are rejected. Forwarded headers are not
trusted or enabled in this increment, so it must not be put behind LAN ingress yet.

Visit `/account/login` and sign in with a password. Password login is sufficient
for administrator SSO and account-state changes. Sensitive writes require sign-in
within five minutes; signing in again with the password satisfies that check.
Passkey enrollment from `/account` is optional. Its framework ceremony still
requires user verification and rejects cross-origin frames. Local-development
readiness remains 503; Enrollment readiness only indicates setup availability.

## Additional people and local clients

```bash
python tools/run.py --operation enroll-household --subject <member-uuid>
python tools/run.py --operation enroll-administrator --subject <administrator-uuid>
python tools/run.py --operation register-client --client sample --redirect https://app.example/callback
```

Account commands prompt for a username and protected password setup. Additional
administration is an explicit controller operation, never public signup or an
application-admin role. The first operator must already exist. Clients are public,
pre-approved first-party clients with exact redirects and mandatory S256 PKCE;
HTTPS or loopback redirects only. Existing client policy is never silently replaced.
No client secret, platform-role scope, dynamic registration, refresh token or service
credential grant is created by this command. Confidential Grafana integration is
still a delivery gate, not implemented by registering it as a public client.

Discovery is at `/.well-known/openid-configuration`; protocol endpoints are
`/connect/authorize`, `/connect/token` and `/connect/userinfo`. ID tokens are signed
and include stable issuer/subject, with profile claims only for granted scopes.
Codes live one minute; access tokens two minutes. Cookies last at most four hours,
without sliding renewal. `prompt=none` does not interact; `prompt=login` and `max_age`
trigger fresh sign-in. Administrative SSO accepts password authentication; passkeys are optional.

Applications own their sessions and local authorization. Central revocation does
not magically terminate a separate application's existing session. UserInfo validates
stored token state; disable/re-enable and recovery revoke outstanding stored tokens.
No authorization code or access token belongs in logs or source configuration.

## Recovery and evidence boundaries

```bash
python tools/run.py --operation recover-operator --subject <exact-existing-administrator-uuid>
```

This trusted controller command requires confirmation of the exact UUID, the exact
existing username, then a replacement password entered twice. It removes that
account's passkeys, clears lockout, re-enables it and revokes sessions/tokens, with
an audit transaction. The recovered password is sufficient for administrator access; passkeys may be re-enrolled optionally.
There is no public recovery endpoint, email reset service or unauthenticated bypass.

Recovery requires the database **and** original private keys. Session-protection XML
is encrypted to the protected local encryption certificate. PFX files rely on strict
directory custody; a copied `.pfx` is sensitive recovery material, not encrypted by
an operator passphrase. The SQLite database is not page-encrypted. A complete,
passphrase-encrypted independent recovery export and restore drill remain mandatory
before production. Do not retire the existing bundle or import secrets yet.

Audit rows contain actor/subject IDs, action, time and outcome, never passwords,
credentials, protocol payloads or record contents. Credential/session authorization
is committed before issuing the cookie; it records authorization, not proof the
browser received it. Account changes roll back if audit persistence fails. JSON
console logging exists; actual LGTM export, backup and trace coverage are not yet
implemented. Keep execution receipts in `.operations/`, not this reusable recipe.
