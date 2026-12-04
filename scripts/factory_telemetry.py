#!/usr/bin/env python3
"""Append-only factory event log and its summary.

  python3 scripts/factory_telemetry.py log --kind agent_run --role triage --result pass
  python3 scripts/factory_telemetry.py summary
  python3 scripts/factory_telemetry.py import-github runs.json
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path


def repo_root() -> Path:
    env = os.environ.get("FACTORY_ROOT")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[1]


def log_path(root: Path | None = None) -> Path:
    path = (root or repo_root()) / ".factory" / "events.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def event_id(event: dict) -> str:
    if event.get("github_run_id") is not None and event.get("kind"):
        return f"github:{event['github_run_id']}:{event['kind']}:{event.get('gate') or ''}"
    payload = {key: event.get(key) for key in ("kind", "issue", "role", "ts", "gate", "result", "attempt", "event")}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]


def read_events(path: Path) -> list[dict]:
    if not path.exists():
        return []
    events = []
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        events.append(json.loads(line))
    return events


def append_event(event: dict, root: Path | None = None) -> bool:
    """Append one event. Return False when the id was already stored."""
    body = dict(event)
    body.setdefault("ts", _now())
    body["id"] = event_id(body)
    path = log_path(root)
    existing = {item.get("id") for item in read_events(path)}
    if body["id"] in existing:
        return False
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(body, sort_keys=True) + "\n")
    return True


def usage_from_claude_log(text: str) -> dict:
    cost = tokens_in = tokens_out = None
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("{"):
            continue
        try:
            data = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        if "input_tokens" in usage:
            tokens_in = usage.get("input_tokens")
        if "output_tokens" in usage:
            tokens_out = usage.get("output_tokens")
        if "total_cost_usd" in data:
            cost = data.get("total_cost_usd")
    return {"cost_usd": cost, "input_tokens": tokens_in, "output_tokens": tokens_out}


def _parse_ts(value: str) -> dt.datetime:
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


def summarise(events: list[dict]) -> dict:
    by_issue: dict[str, list[dict]] = {}
    for event in events:
        issue = event.get("issue")
        if issue is None or issue == "":
            continue
        by_issue.setdefault(str(issue), []).append(event)
    cycles = []
    for issue, rows in sorted(by_issue.items(), key=lambda item: int(item[0]) if str(item[0]).isdigit() else 0):
        rows.sort(key=lambda row: row.get("ts") or "")
        merged = next((row for row in rows if row.get("kind") == "merge" and row.get("gate") == "prod"), None)
        if not merged:
            merged = next((row for row in rows if row.get("kind") == "merge" and row.get("dest") == "main"), None)
        if not merged or not rows[0].get("ts") or not merged.get("ts"):
            continue
        seconds = int((_parse_ts(merged["ts"]) - _parse_ts(rows[0]["ts"])).total_seconds())
        cycles.append({"issue": issue, "seconds": max(seconds, 0)})
    hot = Counter(
        (event.get("gate") or "none", event.get("role") or "none")
        for event in events
        if event.get("result") == "fail"
    )
    return {
        "cycles": cycles,
        "hot_spots": [
            {"gate": gate, "role": role, "fails": count}
            for (gate, role), count in hot.most_common()
        ],
        "cost_usd": sum(float(event.get("cost_usd") or 0) for event in events),
        "input_tokens": sum(int(event.get("input_tokens") or 0) for event in events),
        "output_tokens": sum(int(event.get("output_tokens") or 0) for event in events),
    }


def format_summary(summary: dict) -> str:
    lines = ["Factory telemetry"]
    if not summary["cycles"]:
        lines.append("cycle_time: none yet")
    for cycle in summary["cycles"]:
        lines.append(f"cycle_time issue {cycle['issue']}: {cycle['seconds']}s")
    if not summary["hot_spots"]:
        lines.append("hot_spots: none")
    for spot in summary["hot_spots"]:
        lines.append(f"hot_spot {spot['gate']}/{spot['role']}: {spot['fails']} fail(s)")
    lines.append(f"spend_usd: {summary['cost_usd']}")
    lines.append(f"input_tokens: {summary['input_tokens']}")
    lines.append(f"output_tokens: {summary['output_tokens']}")
    return "\n".join(lines)


def events_from_github_runs(runs: list[dict]) -> list[dict]:
    events = []
    for run in runs:
        branch = str(run.get("headBranch") or "")
        name = str(run.get("name") or "")
        if branch.startswith("release-rc-"):
            gate = "rc"
        elif branch == "main":
            gate = "prod"
        elif branch == "ci" or "gate" in name.lower():
            gate = "ci"
        else:
            gate = "feature"
        conclusion = str(run.get("conclusion") or "")
        events.append(
            {
                "kind": "github",
                "gate": gate,
                "result": "pass" if conclusion == "success" else "fail",
                "github_run_id": run.get("databaseId"),
                "ts": run.get("updatedAt") or run.get("createdAt") or _now(),
                "event": name or "github",
            }
        )
    return events


def _build_event(args: argparse.Namespace) -> dict:
    event = {
        "kind": args.kind,
        "result": args.result,
    }
    if str(args.issue or "").isdigit():
        event["issue"] = int(args.issue)
    if args.area:
        event["area"] = args.area
    if args.role:
        event["role"] = args.role
    if args.gate:
        event["gate"] = args.gate
    if args.attempt is not None:
        event["attempt"] = args.attempt
    if args.cost_usd is not None:
        event["cost_usd"] = args.cost_usd
    if args.input_tokens is not None:
        event["input_tokens"] = args.input_tokens
    if args.output_tokens is not None:
        event["output_tokens"] = args.output_tokens
    if args.github_run_id is not None:
        event["github_run_id"] = args.github_run_id
    if args.event:
        event["event"] = args.event
    if args.dest:
        event["dest"] = args.dest
    if args.ts:
        event["ts"] = args.ts
    return event


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    log = sub.add_parser("log")
    log.add_argument("--kind", required=True)
    log.add_argument("--result", default="pass")
    log.add_argument("--issue", default="")
    log.add_argument("--area", default="")
    log.add_argument("--role")
    log.add_argument("--gate")
    log.add_argument("--attempt", type=int)
    log.add_argument("--cost-usd", dest="cost_usd", type=float)
    log.add_argument("--input-tokens", dest="input_tokens", type=int)
    log.add_argument("--output-tokens", dest="output_tokens", type=int)
    log.add_argument("--github-run-id", dest="github_run_id")
    log.add_argument("--event")
    log.add_argument("--dest")
    log.add_argument("--ts")
    summary = sub.add_parser("summary")
    summary.add_argument("--log")
    imported = sub.add_parser("import-github")
    imported.add_argument("path", nargs="?")
    args = parser.parse_args(argv)
    if args.command == "log":
        created = append_event(_build_event(args))
        print("recorded" if created else "duplicate")
        return 0
    if args.command == "summary":
        path = Path(args.log) if args.log else log_path()
        print(format_summary(summarise(read_events(path))))
        return 0
    raw = Path(args.path).read_text() if args.path else sys.stdin.read()
    runs = json.loads(raw or "[]")
    created = 0
    for event in events_from_github_runs(runs):
        if append_event(event):
            created += 1
    print(f"imported {created}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
