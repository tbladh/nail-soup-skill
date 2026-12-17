#!/bin/bash
set -euo pipefail
server=''
terminate() {
    if [[ -n "$server" ]]; then kill -TERM "$server" 2>/dev/null || true; wait "$server" || true; fi
    exit 0
}
trap terminate TERM INT
ollama serve &
server=$!
for attempt in {1..120}; do
    if ollama list >/dev/null 2>&1; then break; fi
    kill -0 "$server"
    sleep 1
done
model_name=${QUICK_MODEL%:*}
model_tag=${QUICK_MODEL##*:}
manifest="${OLLAMA_MODELS}/manifests/registry.ollama.ai/library/${model_name}/${model_tag}"
manifest_valid() {
    [[ -f "$manifest" ]] || return 1
    local actual
    actual=$(sha256sum "$manifest" | cut -d' ' -f1)
    [[ "$actual" == "$MODEL_MANIFEST_SHA256" || "$actual" == "$MODEL_LOCAL_MANIFEST_SHA256" ]]
}
if ! manifest_valid; then
    ollama pull "$QUICK_MODEL"
fi
if ! manifest_valid; then echo 'Pinned model manifest mismatch; refusing to serve.' >&2; exit 1; fi
ollama run --keepalive=-1m "$QUICK_MODEL" ''
# Exercise non-thinking prompt/decode kernels once before accepting user work.
# This is bounded startup work, never a periodic keep-alive generation loop.
printf -v filler 'warmup %.0s' {1..256}
printf -v body '{"model":"%s","messages":[{"role":"user","content":"Reply OK. Ignore this synthetic startup filler: %s"}],"think":false,"stream":false,"keep_alive":-1,"options":{"num_ctx":%s,"num_predict":2}}' "$QUICK_MODEL" "$filler" "$OLLAMA_CONTEXT_LENGTH"
exec 3<>/dev/tcp/127.0.0.1/11434
printf 'POST /api/chat HTTP/1.1\r\nHost: localhost\r\nContent-Type: application/json\r\nContent-Length: %s\r\nConnection: close\r\n\r\n%s' "${#body}" "$body" >&3
response=$(cat <&3)
exec 3>&-
if ! grep -q '^HTTP/1.1 200' <<<"$response" || ! grep -q '"done":true' <<<"$response"; then
    echo 'Non-thinking startup primer failed; refusing readiness.' >&2
    exit 1
fi
touch /tmp/quick-model-ready
wait "$server"
