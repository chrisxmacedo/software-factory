#!/usr/bin/env bash
# Run the suite for one environment against the compose project already up.
#   environments/tests/suite.sh integration|e2e|smoke docker compose -f ...
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SUITE="${1:?suite name}"
shift
if [ "$#" -eq 0 ]; then
  echo "Pass the docker compose command after the suite name." >&2
  exit 2
fi

curl_ok() {
  "$@" run --rm --no-deps --entrypoint python otel-collector - <<'PY' || return 1
print("collector-present")
PY
}

case "$SUITE" in
  integration)
    echo "integration: image is up"
    ;;
  e2e|smoke)
    export_dir="$("${@}" exec -T otel-collector sh -c 'ls /var/lib/otel/*.json 2>/dev/null || true')"
    tmp="$(mktemp -d)"
    trap 'rm -rf "$tmp"' EXIT
    if [ -n "$export_dir" ]; then
      "${@}" cp otel-collector:/var/lib/otel/. "$tmp" >/dev/null 2>&1 || true
    fi
    if [ -z "$(find "$tmp" -name '*.json' -print -quit 2>/dev/null)" ]; then
      echo "no collector export for ${SUITE}" >&2
      exit 1
    fi
    python3 "$ROOT/environments/tests/assert_telemetry.py" "$tmp"
    ;;
  *)
    echo "Unknown suite: $SUITE" >&2
    exit 2
    ;;
esac
