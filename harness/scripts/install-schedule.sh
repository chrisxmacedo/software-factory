#!/usr/bin/env bash
# Print (or install) cron lines that list factory work.
#
# The crontab starts scripts/poll-signals. A job calls Claude only when its
# "run" field is true. The default jobs only print the queue.
#
#   harness/scripts/install-schedule.sh --print
#   harness/scripts/install-schedule.sh --install

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
MODE="print"
case "${1:-}" in
  ""|--print) MODE="print" ;;
  --install) MODE="install" ;;
  -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
  *) echo "Unknown argument: $1" >&2; exit 2 ;;
esac

TZ_NAME="${FACTORY_TZ:-UTC}"
RUNNER="$ROOT/scripts/poll-signals"
BEGIN="# BEGIN software-factory"
END="# END software-factory"

block="$(python3 - "$ROOT" "$RUNNER" "$TZ_NAME" "$BEGIN" "$END" <<'PY'
import json, sys
root, runner, tz, begin, end = sys.argv[1:]
jobs = json.load(open(root + "/harness/schedules/jobs.json"))["jobs"]
print(begin)
print(f"TZ={tz}")
print(f"# Factory root: {root}")
for job in jobs:
    extra = " --run" if job.get("run") else ""
    print(f"{job['cron']} {runner} --role {job['role']}{extra}  # {job['responsibility']}")
print(end)
PY
)"

printf '%s\n' "$block"
if [ "$MODE" = "print" ]; then
  exit 0
fi

current="$(crontab -l 2>/dev/null || true)"
python3 - "$current" "$block" "$BEGIN" "$END" <<'PY' | crontab -
import sys
current, block, begin, end = sys.argv[1:]
lines = current.splitlines()
kept = []
skipping = False
for line in lines:
    if line.strip() == begin:
        skipping = True
        continue
    if line.strip() == end:
        skipping = False
        continue
    if not skipping:
        kept.append(line)
while kept and kept[-1] == "":
    kept.pop()
if kept:
    kept.append("")
sys.stdout.write("\n".join(kept + block.splitlines()) + "\n")
PY
echo "Installed the software-factory block into the user crontab."
