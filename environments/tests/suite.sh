#!/usr/bin/env bash
# Probe the running stack, then assert telemetry for e2e and smoke.
#   environments/tests/suite.sh integration|e2e|smoke docker compose -f ...
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SUITE="${1:?suite name}"
shift
if [ "$#" -eq 0 ]; then
  echo "Pass the docker compose command after the suite name." >&2
  exit 2
fi

probe() {
  echo "probe ${SUITE}"
  "${@}" exec -T api python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/health").read().decode())'
  "${@}" exec -T web node -e 'fetch("http://127.0.0.1:3000/api/health").then(async (r)=>{const t=await r.text(); console.log(t); if(!r.ok) process.exit(1)}).catch((e)=>{console.error(e); process.exit(1)})'
  "${@}" exec -T worker node -e 'fetch("http://127.0.0.1:8080/healthz").then(async (r)=>{const t=await r.text(); console.log(t); if(!r.ok) process.exit(1)}).catch((e)=>{console.error(e); process.exit(1)})'
}

case "$SUITE" in
  integration)
    probe "${@}"
    echo "integration: ok"
    ;;
  e2e|smoke)
    probe "${@}"
    sleep 3
    tmp="$(mktemp -d)"
    trap 'rm -rf "$tmp"' EXIT
    "${@}" cp otel-collector:/var/lib/otel/. "$tmp"
    if [ -z "$(find "$tmp" -name '*.json' -print -quit)" ]; then
      echo "no collector export for ${SUITE}" >&2
      "${@}" logs otel-collector --tail 50 || true
      exit 1
    fi
    python3 "$ROOT/environments/tests/assert_telemetry.py" "$tmp"
    ;;
  *)
    echo "Unknown suite: $SUITE" >&2
    exit 2
    ;;
esac
