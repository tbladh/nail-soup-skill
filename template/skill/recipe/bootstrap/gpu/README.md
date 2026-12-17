# NVIDIA runtime and verification

Configure the selected GPU host and verify device advertisement and an actual CUDA workload. GPU support is optional for the base cluster.

Follow [the owning runbook](../../docs/gpu-inference.md) for prerequisites, inputs, retry
behaviour, verification and recovery. Commands run from the repository root; choose
the intended inventory explicitly. [Bootstrap index](../README.md).

## Maintained files

- [gpu-cuda-test.yaml](gpu-cuda-test.yaml)
- [gpu-host.yml](gpu-host.yml)
- [gpu-plugin.yaml](gpu-plugin.yaml)
- [gpu-verify.yml](gpu-verify.yml)
