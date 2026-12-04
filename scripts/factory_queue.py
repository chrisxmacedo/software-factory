#!/usr/bin/env python3
"""Queue order, wake-up decisions, priority ageing, and hot-spot issues."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from collections import defaultdict

PRIORITIES = ("priority-urgent", "priority-high", "priority-normal", "priority-low")
WORK_FOR_ROLE = {
    "triage": {"needs-triage"},
    "reviewer": {"needs-review"},
    "escalation": {"needs-human"},
    "orchestrator": {"approved", "rc-open", "rc-fix-validated", "promote-approved"},
    "implementer": {"ready", "gates-failed", "claimed", "in-progress", "rc-fixing"},
}


def priority_rank(labels: set[str]) -> int:
    for index, name in enumerate(PRIORITIES):
        if name in labels:
            return index
    return PRIORITIES.index("priority-normal")


def sort_queue(issues: list[dict]) -> list[dict]:
    def key(issue: dict) -> tuple:
        labels = {label["name"] if isinstance(label, dict) else label for label in issue.get("labels") or []}
        created = issue.get("createdAt") or issue.get("updatedAt") or ""
        return (priority_rank(labels), created, int(issue.get("number") or 0))

    return sorted(issues, key=key)


def choose_issue(issues: list[dict], role: str, login: str = "") -> dict | None:
    wanted = WORK_FOR_ROLE.get(role, set())

    def names(issue: dict) -> set[str]:
        return {label["name"] if isinstance(label, dict) else label for label in issue.get("labels") or []}

    def people(issue: dict) -> list[str]:
        return [
            person["login"] if isinstance(person, dict) else person
            for person in issue.get("assignees") or []
        ]

    if role == "implementer":
        mine = [
            issue
            for issue in issues
            if login and login in people(issue) and names(issue) & {"claimed", "in-progress", "gates-failed", "rc-fixing"}
        ]
        free = [
            issue
            for issue in issues
            if not people(issue) and names(issue) & {"ready", "gates-failed", "rc-fixing"}
        ]
        ordered = sort_queue(mine or free)
        return ordered[0] if ordered else None
    chosen = [issue for issue in issues if names(issue) & wanted]
    ordered = sort_queue(chosen)
    return ordered[0] if ordered else None


def next_priority(labels: set[str], age_hours: float, threshold_hours: float) -> str | None:
    if age_hours < threshold_hours:
        return None
    current = next((name for name in PRIORITIES if name in labels), "priority-normal")
    index = PRIORITIES.index(current)
    if index == 0:
        return None
    return PRIORITIES[index - 1]


def _label_name(event: dict) -> str:
    label = event.get("label") or {}
    if isinstance(label, dict):
        return str(label.get("name") or "")
    return str(label or "")


def decide_wake(event_name: str, payload: dict) -> dict:
    """Return role and issue for one GitHub event. Empty role means do not wake anyone."""
    action = str(payload.get("action") or "")
    if event_name == "issues" and action in {"opened", "labeled"}:
        issue = payload.get("issue") or {}
        label = _label_name(payload) if action == "labeled" else "needs-triage"
        if action == "opened":
            label = "needs-triage"
        role = _role_for_label(label)
        if not role:
            return {"role": "", "issue": ""}
        return {"role": role, "issue": str(issue.get("number") or ""), "order": "priority" if role == "implementer" else "event"}
    if event_name == "pull_request" and action == "labeled":
        label = _label_name(payload)
        pull = payload.get("pull_request") or {}
        if label == "promote-approved":
            return {"role": "orchestrator", "issue": _issue_from_body(pull.get("body") or ""), "order": "event"}
        return {"role": "", "issue": ""}
    if event_name in {"check_suite", "check_run"} and action == "completed":
        conclusion = str(payload.get(event_name, payload).get("conclusion") or payload.get("conclusion") or "")
        check = payload.get(event_name) or payload
        if isinstance(check, dict) and check.get("conclusion"):
            conclusion = str(check.get("conclusion"))
        body = ""
        pulls = check.get("pull_requests") if isinstance(check, dict) else None
        head = ""
        if pulls:
            body = ""
            head = str((pulls[0].get("head") or {}).get("ref") or "")
        role = "implementer" if conclusion != "success" else ("orchestrator" if head.startswith("release-rc-") else "reviewer")
        return {"role": role, "issue": "", "order": "priority" if role == "implementer" else "event", "head": head}
    if event_name == "push":
        ref = str(payload.get("ref") or "")
        if ref.startswith("refs/heads/release-rc-"):
            return {"role": "orchestrator", "issue": "", "order": "event"}
        return {"role": "", "issue": ""}
    return {"role": "", "issue": ""}


def _role_for_label(label: str) -> str:
    return {
        "needs-triage": "triage",
        "ready": "implementer",
        "gates-failed": "implementer",
        "rc-fixing": "implementer",
        "claimed": "implementer",
        "in-progress": "implementer",
        "needs-review": "reviewer",
        "needs-human": "escalation",
        "approved": "orchestrator",
        "rc-open": "orchestrator",
        "rc-fix-validated": "orchestrator",
        "promote-approved": "orchestrator",
    }.get(label, "")


def _issue_from_body(body: str) -> str:
    import re
    match = re.search(r"Issue:\s*#(\d+)", body or "")
    return match.group(1) if match else ""


def repeated_failures(events: list[dict], threshold: int) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for event in events:
        if event.get("result") != "fail":
            continue
        area = event.get("area") or event.get("check") or "/".join(
            part for part in (str(event.get("gate") or ""), str(event.get("event") or event.get("role") or "")) if part
        )
        if not area:
            area = "unknown"
        groups[area].append(event)
    return {area: rows for area, rows in groups.items() if len(rows) >= threshold}


def already_open(area: str, bodies: list[str]) -> bool:
    marker = f"Hot spot: {area}"
    return any(marker in (body or "") for body in bodies)


def hot_spot_issue(area: str, rows: list[dict]) -> dict:
    lines = [f"Hot spot: {area}", "", "The same check failed gates at least this many times:", ""]
    for row in rows[:20]:
        lines.append(
            f"- {row.get('ts') or ''} issue {row.get('issue') or '-'} {row.get('gate') or ''} {row.get('event') or ''} {row.get('role') or ''}"
        )
    lines.append("")
    lines.append("This issue was opened by the telemetry feedback job. A person triages it.")
    return {"title": f"Repeated gate failure: {area}", "body": "\n".join(lines), "labels": ["needs-triage"]}


def age_hours(created_at: str, now: dt.datetime) -> float:
    if not created_at:
        return 0
    created = dt.datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    return (now - created).total_seconds() / 3600


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("select")
    sub.add_parser("wake")
    sub.add_parser("hot-spots")
    args, _rest = parser.parse_known_args(argv)
    payload = json.load(sys.stdin)
    if args.command == "select":
        role = payload.get("role") or ""
        login = payload.get("login") or ""
        chosen = choose_issue(payload.get("issues") or [], role, login)
        if not chosen:
            return 0
        print(chosen.get("number") or "")
        return 0
    if args.command == "wake":
        decision = decide_wake(payload.get("event_name") or "", payload.get("event") or {})
        print(json.dumps(decision))
        return 0
    found = repeated_failures(payload.get("events") or [], int(payload.get("threshold") or 3))
    bodies = payload.get("open_bodies") or []
    opened = []
    for area, rows in sorted(found.items()):
        if already_open(area, bodies):
            continue
        opened.append(hot_spot_issue(area, rows))
    print(json.dumps(opened))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
