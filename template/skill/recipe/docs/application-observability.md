# Connect an application to shared observability

Read this contract from the selected platform checkout on every deployment.
Application repositories own instrumentation, deployment settings, dashboards,
alerts and recovery instructions. This repository owns the shared LGTM services,
collectors, retention, access rules and encrypted backup schedule. Do not copy
platform deployments into application repositories or install a second collector.

## Logs

Write one structured JSON event per line to stdout/stderr. The node Alloy collector
reads Kubernetes CRI log files and forwards them to Loki. Do not write operational
logs only inside a container filesystem. Include UTC timestamp, severity,
`service.name`, `service.version`, deployment environment, event name and message.
Include trace/span IDs for traced requests. Use request IDs for untraced requests;
accept/generate bounded IDs and do not trust arbitrary user text as an identifier.

Never log passwords, tokens, cookies, authorization headers, private keys,
connection strings with credentials, prompts, model output, or request/response
bodies by default. Redact at the application boundary; collector redaction is
defense in depth and cannot guarantee removal of every secret. Exception messages
and URLs can also contain secrets. Log route templates rather than query strings.
Use predictable event names and severity; avoid health-check success noise.
Container files and journals remain local, bounded sources; central ingestion can
have gaps during outages. Do not claim exactly-once logging.

## Traces

Use an OpenTelemetry SDK for the application's language and propagate W3C
`traceparent`/`tracestate` through inbound/outbound HTTP and supported queue calls.
Set these ordinary deployment settings (application repository owns them):

```yaml
env:
  - {name: OTEL_SERVICE_NAME, value: example-api}
  - {name: OTEL_RESOURCE_ATTRIBUTES, value: 'service.namespace=example,service.version=<immutable-release>,deployment.environment.name=home'}
  - {name: OTEL_EXPORTER_OTLP_ENDPOINT, value: 'http://tempo.home-observability.svc.cluster.local:4318'}
  - {name: OTEL_EXPORTER_OTLP_PROTOCOL, value: http/protobuf}
  - {name: OTEL_TRACES_SAMPLER, value: parentbased_traceidratio}
  - {name: OTEL_TRACES_SAMPLER_ARG, value: '0.1'}
```

Enable only traces for this endpoint. Metrics and logs use the separate paths
below; Tempo is not a general OTLP metrics/logs receiver. Confirm your SDK honors
these variables. Batch exports with bounded queues and timeouts; telemetry failure
must not break application requests. Ten percent is an initial sampling budget,
not a promise to retain every error. Choose full sampling for bounded acceptance
tests, then restore the normal setting. Exclude secrets, payloads and high-cardinality
user data from span attributes. Record route templates, duration and status.

The namespace owner must opt in with label `nail-soup/telemetry: enabled` and
permit egress to namespace `home-observability`, Tempo TCP 4318, plus cluster DNS.
The platform ingress policy permits this labelled namespace only on OTLP HTTP.
Do not expose OTLP on a LAN Ingress or invent an unauthenticated public receiver.
HTTP here is an internal trusted-cluster connection, not end-to-end encryption.
Applications requiring stronger tenant isolation need a separately reviewed path.

## Metrics

Expose Prometheus/OpenMetrics at a dedicated internal Service port/path. Include
request rate, errors and latency histograms, dependency failures, queue depth and
background job outcomes where meaningful. Use bounded labels: service, route
template, method and status class. Never use user IDs, request/trace IDs, URLs with
parameters or arbitrary exception text as metric labels. Use histograms with
buckets matched to the service's latency objectives. Keep liveness/readiness
probes independent of the telemetry backend.

Register each scrape explicitly in `config/observability-targets.json`, for example:

```json
{"metrics":[{"namespace":"example","service":"example-metrics","port":9090,"path":"/metrics"}]}
```

The Service must exist before platform reconciliation. Allow its metric port from
the control-plane host management address (the host Alloy scraper), resolve its current ClusterIP
through the owning playbook, and run
`bootstrap/observability/application-targets.yml` for a collector-only target
refresh, or `bootstrap/observability/observability.yml` for full stack deployment. Current
registration supports internal HTTP endpoints without credentials; authenticated
or HTTPS metric endpoints require extending the owning collector configuration,
not embedding secrets in this file. Annotation-only discovery is not enabled.

## Dashboards, alerts and acceptance

Keep dashboard JSON and alert-rule sources in the application repository, pinned
to the release. Use provisioned datasource UIDs `loki`, `mimir` and `tempo`.
Request explicit platform provisioning for application dashboards/rules; merely
committing JSON to an application repository does not install it. There is no
automatic alert delivery configured by this initial stack. Define service
objectives and choose an independently reachable notification destination before
claiming alert coverage.

Acceptance must make a synthetic request with a known trace ID and verify:

1. A sanitized structured log is queryable in Loki with node/file labels, and its
   JSON fields identify the application/release and correlate to the trace.
2. The trace is retrievable by ID in Tempo, with an inbound span and expected
   outbound child spans. Do not mistake an empty healthy receiver for coverage.
3. Mimir shows the registered scrape `up=1` and application counters/histograms
   change after the request; absence of a series is not zero errors.
4. An intentional bounded failure produces the expected error signal, and the
   application remains available if telemetry export is temporarily unavailable.
5. The nexus discovers the deployed workload/service. Record instrumentation,
   sampling, scrape registration, dashboard/rule ownership and known gaps in the
   application handoff. No application dependency security scan is implied.

See [observability operations](observability.md) for private Grafana access,
retention, backup receipts, restore and rollback. Telemetry backups do not back up
application business data; register that separately through the existing backup
contract in [operations](operations.md#registered-application-volume-backups).
