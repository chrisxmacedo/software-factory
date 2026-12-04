#!/usr/bin/env bash
# Run one factory role with Claude Code in headless mode.
#
# Loads CLAUDE.md, skills, subagents, and the authority hook. Permission
# prompts are denied rather than blocking. FACTORY_ROLE is exported so the
# hook knows which seatbelt to apply.
#
#   harness/scripts/claude-headless.sh --agent triage --prompt-file harness/prompts/triage.md
#   harness/scripts/claude-headless.sh --dry-run --agent triage --prompt-file harness/prompts/triage.md

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

DRY=0
AGENT=""
PROMPT_FILE=""
BUDGET="${CLAUDE_MAX_BUDGET_USD:-2.00}"
MAX_TURNS="${CLAUDE_MAX_TURNS:-40}"
TIMEOUT_SECONDS="${CLAUDE_TIMEOUT_SECONDS:-1800}"

while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1; shift ;;
    --agent) AGENT="${2:?--agent needs a name}"; shift 2 ;;
    --prompt-file) PROMPT_FILE="${2:?--prompt-file needs a path}"; shift 2 ;;
    --budget) BUDGET="${2:?--budget needs an amount}"; shift 2 ;;
    -h|--help)
      sed -n '2,12p' "$0"
      exit 0
      ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

case "$AGENT" in
  triage|implementer|reviewer|escalation|orchestrator) ;;
  *) echo "Unknown agent: ${AGENT:-<missing>}" >&2; exit 2 ;;
esac

if [ -z "$PROMPT_FILE" ] || [ ! -f "$PROMPT_FILE" ]; then
  echo "Prompt file not found: ${PROMPT_FILE:-<missing>}" >&2
  exit 2
fi

export FACTORY_ROLE="$AGENT"
export FACTORY_ROOT="$ROOT"
export CLAUDE_PROJECT_DIR="$ROOT"

mkdir -p "$ROOT/outputs/logs"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
LOG="$ROOT/outputs/logs/${AGENT}-${STAMP}.json"
LOCK="$ROOT/outputs/logs/${AGENT}.lock"

CMD=(
  claude
  -p
  --agent "$AGENT"
  --permission-mode dontAsk
  --output-format json
  --max-budget-usd "$BUDGET"
  --max-turns "$MAX_TURNS"
  --allowedTools "Read,Grep,Glob,Bash,Write,Edit,Skill"
  --disallowedTools "NotebookEdit"
  --append-system-prompt-file "$ROOT/CLAUDE.md"
)

if [ -f "$ROOT/HALT" ]; then
  echo "HALT file present ($ROOT/HALT): not starting ${AGENT}." >&2
  exit 3
fi

if [ "$DRY" -eq 1 ]; then
  printf 'dry-run agent=%s budget=%s max_turns=%s timeout=%ss prompt=%s\n' \
    "$AGENT" "$BUDGET" "$MAX_TURNS" "$TIMEOUT_SECONDS" "$PROMPT_FILE"
  printf '%q ' "${CMD[@]}"
  printf '< %q\n' "$PROMPT_FILE"
  printf 'log=%s\n' "$LOG"
  exit 0
fi

if ! command -v claude >/dev/null 2>&1; then
  echo "claude is not on PATH. Install Claude Code, then run this again." >&2
  exit 127
fi

if ! mkdir "$LOCK" 2>/dev/null; then
  echo "A ${AGENT} run is already in progress ($LOCK)." >&2
  exit 1
fi
trap 'rmdir "$LOCK" 2>/dev/null || true' EXIT

set +e
if command -v timeout >/dev/null 2>&1; then
  timeout --kill-after=30 "$TIMEOUT_SECONDS" "${CMD[@]}" < "$PROMPT_FILE" | tee "$LOG"
  code=${PIPESTATUS[0]}
else
  "${CMD[@]}" < "$PROMPT_FILE" | tee "$LOG"
  code=${PIPESTATUS[0]}
fi
set -e
if [ -f "$LOG" ]; then
  FACTORY_ROOT="$ROOT" FACTORY_ROLE="$AGENT" FACTORY_ISSUE="${FACTORY_ISSUE:-}" FACTORY_ATTEMPT="${FACTORY_ATTEMPT:-1}" \
    CLAUDE_LOG="$LOG" RUN_CODE="$code" python3 - <<'PY' || true
import os, sys
sys.path.insert(0, os.path.join(os.environ["FACTORY_ROOT"], "scripts"))
import factory_telemetry
from pathlib import Path
usage = factory_telemetry.usage_from_claude_log(Path(os.environ["CLAUDE_LOG"]).read_text(errors="replace"))
event = {
    "kind": "agent_run",
    "role": os.environ.get("FACTORY_ROLE") or "",
    "result": "pass" if os.environ.get("RUN_CODE") == "0" else "fail",
    "attempt": int(os.environ.get("FACTORY_ATTEMPT") or "1"),
    "event": "agent_run",
}
issue = os.environ.get("FACTORY_ISSUE") or ""
if issue.isdigit():
    event["issue"] = int(issue)
event.update({key: value for key, value in usage.items() if value is not None})
factory_telemetry.append_event(event)
PY
fi
exit "$code"
