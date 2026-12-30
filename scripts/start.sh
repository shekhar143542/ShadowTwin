#!/usr/bin/env bash
# Start the whole ShadowTwin demo with one command.
#   ./scripts/start.sh
# Then open:  shop http://localhost:3000 · attacker http://localhost:3001 · dashboard http://localhost:3002
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
PY="$ROOT/.venv/bin/python"

pids=()
cleanup() { echo; echo "stopping…"; for p in "${pids[@]}"; do kill "$p" 2>/dev/null || true; done; }
trap cleanup EXIT INT TERM

echo "starting real shop (private) on 8001…"
"$PY" -m uvicorn services.shop_api.main:app --host 127.0.0.1 --port 8001 --log-level warning & pids+=($!)

echo "starting ephemeral twin shop (private) on 8002…"
TWIN=1 "$PY" -m uvicorn services.shop_api.main:app --host 127.0.0.1 --port 8002 --log-level warning & pids+=($!)

echo "starting ShadowTwin gateway on 8000…"
PYTHONPATH="$ROOT" "$PY" -m uvicorn services.shadowtwin.gateway:app --host 127.0.0.1 --port 8000 --log-level warning & pids+=($!)

for app in shop attacker dashboard; do
  echo "starting $app website…"
  ( cd "apps/$app" && npm run dev >/tmp/st_$app.log 2>&1 ) & pids+=($!)
done

echo
echo "ShadowTwin is up:"
echo "  shop       http://localhost:3000"
echo "  attacker   http://localhost:3001"
echo "  dashboard  http://localhost:3002"
echo "Press Ctrl+C to stop everything."
wait
