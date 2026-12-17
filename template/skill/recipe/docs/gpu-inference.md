# Optional preemptible inference worker

Choose a model and immutable artifact hashes for the selected worker's measured
memory and GPU capacity. The operator owns model selection, context length,
resource limits and residency policy. No household model catalogue is supplied.

`bootstrap/ai/gpu-inference.yml` integrates the optional preemptible inference service.
Set gpu_inference_worker to an enrolled worker with validated NVIDIA acceleration.
Select the model artifact and resource limits in config/gpu-inference.json. If the
worker will be tested through the AI gateway, register its model and set
ai_gpu_model_id to the resulting gateway alias. Check preemption after deploying.

Measure first-token latency, resident memory and requested tool behaviour with a
bounded request. Test release/reacquisition of GPU capacity and recovery after a
restart. Keep the base cluster usable when inference is unavailable.
