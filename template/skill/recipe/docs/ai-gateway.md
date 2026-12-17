# Optional AI gateway

Select model servers, models, capabilities, origins and resource limits explicitly.
Keep backend registrations in site configuration and client/admin credentials in
protected stores. Do not copy a model catalogue or host address from another site.

`bootstrap/ai/` owns the shared gateway, client interfaces and backup integration.
Inspect each playbook's configuration requirements and pinned artifacts before
execution. Separate upstream service ownership from application instrumentation.

Verify authenticated model discovery, denied unauthenticated access, a bounded
inference request and requested tool-call behaviour. Verify persistence and restore
for retained conversation and gateway state. Do not infer cloud fallback or GPU
availability; test the configured routes and advertised capabilities.
