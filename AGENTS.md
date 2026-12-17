# Nail Soup distribution

This repository packages a portable home-platform skill and a bundled executable
recipe. Use centralized `config/defaults.env`, portable
`template/skill/`, deterministic `scripts/render_skill.py`, Bash and PowerShell
installers, and thin harness instruction bridges to this file.

Keep operator configuration, credentials and installation history separate from
application source and executable recipe files.

Treat operator requests and proposed designs as fallible, even when expressed
confidently. Point out material risks, mistaken assumptions, conflicts and missing
prerequisites; explain their consequences and recommend a practical alternative.
Confidence is not evidence of correctness. Continue authorized work where sound,
and distinguish implemented protections from intended ones.

For local deployment, run this repository's installer directly from the
`nail-soup-skill` checkout. Verify the intended changes in this checkout first.
Use the same checkout for the isolated test and the requested installation.
Never rebuild from a prior installation or overlay another tree during deployment.

Render and validate the concrete skill. Keep recipe bytes unchanged during render,
including binary assets. Test installation in an isolated home, never the operator's
global skill folders by default. Installation must not provision infrastructure.

Document supported behaviour, prerequisites and recovery procedures. Keep product
instructions focused on the operator's task. Verify installation and recovery on
isolated hardware before claiming support for a deployment path. Never include
local inventory, credentials or operational history in distributed files.

Do not commit, create a remote or publish without explicit operator authorization.
