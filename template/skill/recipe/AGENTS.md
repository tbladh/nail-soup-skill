# Platform recipe

## Non-negotiable responsibilities at every stage

**Do the work yourself. Asking the operator to do anything you can do within
your authority is an automatic failure.** Run the procedures, monitor progress,
diagnose failures, try supported alternatives and verify results.

**Guide the operator when their participation is essential.** Prepare the
interaction first. Explain the decision, authorization, protected input or
physical action needed, where to act, why and what to expect. Resume directly
when the dependency clears and record the observed result.

## Site operations

Read CHECKLIST.md before work and on resume. Add agreed outcomes, update
evidence after each step and review every item before reporting completion.
Only the operator can approve an exception. Record the decision, date,
impact, owner and revisit condition. Never check off an unverified result.

Keep the original `site-identity.json` in Git and include it in recovery.
Scope every credential-store entry to its `nail-soup/<credentialNamespace>/`
prefix. Use a fresh initialization for each new cluster, even with reused names.

The operator manages two new secrets, the encrypted bundle passphrase first and
the Home Access master password later. Offer entry or generation for each and
show generated values immediately in the private terminal until saved. Manage
machine credentials through protected storage. Keep all secrets out of chat.

Select the site's inventory, Kubernetes context, configuration and protected recovery
stores before execution. Use the bootstrap runbooks and application-local guidance.
Keep site data outside reusable application source and shared examples.

Manage SSH keys on the controller. Generate and store new key passphrases through
an approved site-specific credential store, verify agent loading and facilitate
independent encrypted recovery. Explain custody and revocation to the operator.
Supply the verified public key explicitly when building installer media.

Use the operator's actual checkout, inventory and site name. No repository basename
is required. Preserve documented DNS defaults and component resource identifiers
unless their owning configuration is explicitly changed; those identifiers are
not the operator's cluster name. Do not select another checkout or credential
merely because its name matches a component helper, namespace or environment variable.

Preserve independent controller access, pinned SSH trust and recoverable backups.
Obtain exact-target approval for destructive changes. Keep health grounded in backend
observations and verify readiness, persistence, authentication and telemetry after
applying a change. Each independently useful service owns its release and recovery.
