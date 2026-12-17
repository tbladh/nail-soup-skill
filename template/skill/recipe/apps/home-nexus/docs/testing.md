# Testing

Run `python apps/home-nexus/tools/check.py` from the repository root, or
`python tools/check.py` from the application. Prerequisites: Python 3, Node.js,
and Linux/WSL Python for backend tests (`review.py` uses `fcntl`). No third-party
Python/Node packages, site inventory, credentials or live cluster are needed.

The runner uses native Node and a WSL Python subprocess on Windows; on Linux it
uses native Python/Node. Backend imports use `src/`; tests stay outside the runtime
payload. The runner checks JavaScript syntax, Python tests, Node browser-logic tests
and a real public-source content build without saving generated output into source.

Coverage includes source failure/staleness, safe projection/rendering, workflow
evidence, review validation, publication boundaries and relative-time rendering.
It also checks grouped changes/restarts/events, disposable Job totals, log-error
classification, missing-source history, token-budget fallback and overdue review
warnings. Tokenizer accuracy and model output are separately checked against the
deployed gateway/model; synthetic tests do not establish actual token counts.
Browser-logic tests are synthetic and are not an interactive browser acceptance test.

Live verification is separate: `tools/verify.py` uses the selected site's CA and
endpoint. Platform preview and isolation checks require a verified controller;
see [operations](operations.md). Put dated results in `.operations/`.
