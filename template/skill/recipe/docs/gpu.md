# Optional GPU support

Discover the selected worker's hardware and driver compatibility. Check host driver,
container runtime and image architecture before enabling GPU scheduling. Do not
infer capacity from a model name or from another household's acceptance results.

Use `bootstrap/gpu/gpu-host.yml` and the pinned device plugin after reviewing their
inputs. Verify host `nvidia-smi`, advertised `nvidia.com/gpu`, and a CUDA test pod
that requests and actually uses the device. Repeat after kernel, driver or runtime
changes. Scheduling availability does not establish inference latency or memory headroom.

Preserve known-good packages and an independent management route during updates.
Record observed hardware, validation and rollback in the site's operational records.
