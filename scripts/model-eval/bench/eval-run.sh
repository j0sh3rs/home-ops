#!/bin/sh
# Run inside the model-eval pod: download GGUF, llama-bench, serve, wait for /v1/models.
# usage: eval-run.sh <hf-resolve-url> <file.gguf> <label> [ctx]
set -e
URL=$1
FILE=$2
LABEL=$3
CTX=${4:-32768}
MODEL=/models/$FILE

[ -f "$MODEL" ] || {
  echo "downloading $FILE"
  curl -fsSL --retry 3 -o "$MODEL.part" "$URL"
  mv "$MODEL.part" "$MODEL"
}
ls -lh "$MODEL"

# stop any resident server and wait for VRAM release BEFORE benching
pkill -f llama-server 2>/dev/null || true
for i in $(seq 1 30); do pgrep -f llama-server >/dev/null 2>&1 || break; sleep 2; done

echo "=== llama-bench $FILE (ctx $CTX) ==="
llama-bench -m "$MODEL" -p 512 -n 128 2>&1 | tail -8 || true

echo "=== serving $LABEL on :8080 (ctx $CTX) ==="
nohup llama-server -m "$MODEL" --host 0.0.0.0 --port 8080 -c "$CTX" \
  --flash-attn on --cache-type-k q8_0 --jinja --parallel 1 \
  > "/work/serve-$LABEL.log" 2>&1 &
for i in $(seq 1 240); do
  sleep 5
  if curl -fsS http://127.0.0.1:8080/v1/models >/dev/null 2>&1; then
    echo "READY $LABEL"
    curl -fsS http://127.0.0.1:8080/v1/models
    exit 0
  fi
  [ "$i" = 120 ] && tail -5 "/work/serve-$LABEL.log" || true
done
echo "TIMEOUT waiting for $LABEL"; tail -20 "/work/serve-$LABEL.log"; exit 1
