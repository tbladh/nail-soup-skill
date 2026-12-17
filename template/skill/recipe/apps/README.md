# Operational applications

Home Nexus provides backend-grounded operational observations. Home Access provides
identity and access. Each application owns its source, tests, manifests, release
and recovery instructions. Shared naming, trust, collectors and backup infrastructure
remain platform responsibilities. Independent product applications keep their own
repositories and use the [deployment contract](../DEPLOYMENT.md).

Give independently useful services separate deployment, readiness and recovery
units. Runtime membership and health come from backend discovery, not fixed host
lists or curated prose. Read each application's AGENTS.md before changing it.
