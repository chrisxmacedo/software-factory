#!/usr/bin/env python3
"""PreToolUse hook for the software factory.

The seatbelt is the same for every session: no force-push, no deleted
branches, no secret reads, and no edits to this hook or the git hooks.
Only the orchestrator merges, and it never merges main into another branch.
Triage, review, and escalation do not write code. The implementer writes
code on feature branches and, for a release fix, on the release branch.

Exit 0 and a JSON "approve" decision allow the call. Exit 2 denies it.
A crash is a deny, because a non-2 exit would let the call through.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

ROLES = ("triage", "implementer", "reviewer", "escalation", "orchestrator")
READ_TOOLS = {
    "Read",
    "Grep",
    "Glob",
    "LS",
    "WebFetch",
    "WebSearch",
    "Skill",
    "TodoWrite",
    "ToolSearch",
    "ListMcpResources",
    "ReadMcpResource",
}
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
CODE_ROLES = {"implementer"}
GIT_READ = {"status", "diff", "log", "show", "remote", "rev-parse", "fetch", "ls-remote"}
SCRIPT_ROLES = {
    "claim": {"implementer"},
    "release": {"implementer"},
    "run-gates": {"implementer", "orchestrator"},
    "setup-labels": set(),
    "mark-gate": set(),
    "poll-signals": set(),
    "merge": {"orchestrator"},
    "image-gates": {"implementer", "orchestrator"},
    "check-environments": {"implementer", "orchestrator"},
}
LABEL_ADD = {
    "triage": {"ready", "needs-human"},
    "implementer": {"claimed", "in-progress", "needs-review", "needs-human"},
    "reviewer": {"approved", "in-progress", "needs-human"},
    "escalation": {"needs-human"},
    "orchestrator": {"rc-open", "rc-fix-validated"},
}
LABEL_REMOVE = {
    "triage": {"needs-triage"},
    "implementer": {"ready", "claimed", "in-progress", "gates-failed", "rc-fixing"},
    "reviewer": {"needs-review"},
    "escalation": set(),
    "orchestrator": {"approved", "rc-open", "rc-fixing", "rc-fix-validated"},
}
PROTECTED_FILES = {
    "harness/scripts/guard_authority.py",
    "harness/claude/settings.json",
    "harness/mcp/mcp.json",
    ".claude/settings.json",
    ".mcp.json",
    "scripts/claim",
    "scripts/release",
    "scripts/setup-labels",
    "scripts/run-gates",
    "scripts/mark-gate",
    "scripts/poll-signals",
}
SHELL_READ = {"ls", "cat", "head", "tail", "wc", "find", "grep", "jq", "date", "pwd", "printf", "echo", "true", "test"}
PROTECTED_BRANCHES = {"main", "ci"}


def project_root() -> Path:
    env = os.environ.get("CLAUDE_PROJECT_DIR") or os.environ.get("FACTORY_ROOT")
    if env:
        return Path(env).resolve()
    return Path.cwd().resolve()


def role_of(event: dict) -> str:
    for key in ("agent_type", "subagent_type", "agent"):
        value = str(event.get(key) or "")
        if value in ROLES:
            return value
    env = os.environ.get("FACTORY_ROLE", "")
    return env if env in ROLES else ""


def decide(event: dict, root: Path | None = None) -> tuple[str, str]:
    root = (root or project_root()).resolve()
    tool = str(event.get("tool_name") or event.get("tool") or "")
    payload = event.get("tool_input") or {}
    if not isinstance(payload, dict):
        payload = {}
    role = role_of(event)

    if tool == "Read":
        path = str(payload.get("file_path") or payload.get("path") or "")
        if path and _sensitive(path):
            return "deny", "Refusing to read a secret."
        return "approve", "read"
    if tool in READ_TOOLS:
        return "approve", "read"
    if tool == "Agent":
        return _decide_agent(role, payload)
    if tool in WRITE_TOOLS:
        return _decide_write(tool, role, payload, root)
    if tool == "Bash":
        return _decide_bash(str(payload.get("command") or ""), role, root)
    if tool.startswith("mcp__") or tool.startswith("mcp_"):
        return "deny", "Use gh for GitHub. This role does not call other servers."
    return "deny", f"{tool or 'unknown tool'} is outside this factory role."


def _decide_agent(role: str, payload: dict) -> tuple[str, str]:
    if role:
        return "deny", "A role does not spawn another agent. Leave a signal."
    name = str(payload.get("subagent_type") or payload.get("agent") or payload.get("name") or "")
    if name in ROLES:
        return "approve", name
    return "deny", "The main session may spawn only triage, implementer, reviewer, or escalation."


def _decide_write(tool: str, role: str, payload: dict, root: Path) -> tuple[str, str]:
    if tool == "NotebookEdit":
        return "deny", "Notebook edits are outside the factory."
    if role and role not in CODE_ROLES:
        return "deny", f"{role} does not edit files. Leave a comment or a label."
    paths = []
    for key in ("file_path", "path", "notebook_path"):
        if payload.get(key):
            paths.append(str(payload[key]))
    edits = payload.get("edits")
    if isinstance(edits, list):
        for edit in edits:
            if isinstance(edit, dict) and edit.get("file_path"):
                paths.append(str(edit["file_path"]))
    if not paths:
        return "deny", "Refusing a write with no path."
    for path in paths:
        rel = _relative(path, root)
        if rel is None:
            return "deny", f"Refusing to write {path} outside the repository."
        if _sensitive(path) or _protected(rel):
            return "deny", f"Refusing to write {rel}."
        if role and role not in CODE_ROLES:
            return "deny", f"{role} does not edit files."
    return "approve", "write"


def _relative(path: str, root: Path) -> str | None:
    raw = Path(path)
    if ".." in raw.parts:
        return None
    candidate = raw if raw.is_absolute() else root / raw
    try:
        resolved = candidate.resolve()
        rel = resolved.relative_to(root.resolve())
    except (OSError, ValueError):
        return None
    return rel.as_posix()


def _protected(rel: str) -> bool:
    return rel in PROTECTED_FILES or rel.startswith(".githooks/")


def _sensitive(path: str) -> bool:
    name = Path(path).name.lower()
    if name in {".env", ".env.local"} or name.startswith(".env."):
        if name.endswith(".example"):
            return False
        return True
    return name.endswith(".pem") or "id_rsa" in name or "credentials" in name


def _decide_bash(command: str, role: str, root: Path) -> tuple[str, str]:
    if not command.strip():
        return "deny", "Empty command."
    try:
        segments = split_shell(command)
    except ValueError as exc:
        return "deny", str(exc)
    if not segments:
        return "deny", "Empty command."
    for segment in segments:
        verdict, reason = _decide_segment(segment, role, root)
        if verdict != "approve":
            return verdict, reason
    return "approve", "bash"


def _decide_segment(segment: str, role: str, root: Path) -> tuple[str, str]:
    if _redirects(segment) and role and role not in CODE_ROLES:
        return "deny", "Refusing a redirect that writes a file."
    try:
        argv = shlex.split(segment, posix=True)
    except ValueError as exc:
        return "deny", f"Could not parse command: {exc}"
    if not argv:
        return "deny", "Empty command."
    while argv and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", argv[0]):
        if "$(" in argv[0] or "`" in argv[0]:
            return "deny", "Refusing a command substitution."
        argv = argv[1:]
    if not argv:
        return "deny", "Nothing to run."
    script = _factory_script(argv)
    if script:
        allowed = SCRIPT_ROLES[script]
        if role and role not in allowed:
            return "deny", f"{role} does not run scripts/{script}."
        return "approve", script
    binary = Path(argv[0]).name
    if binary in {"sudo", "rm", "dd", "mkfs", "ssh", "scp", "kubectl"}:
        return "deny", f"{binary} is outside the factory."
    if binary in {"curl", "wget"} and role and role not in CODE_ROLES:
        return "deny", f"{role} does not call {binary}."
    if binary == "git":
        return _decide_git(argv[1:], role, root)
    if binary == "gh":
        return _decide_gh(argv[1:], role)
    if binary in {"python3", "python", "node", "npm", "npx", "uv", "pytest", "ruff", "mypy"}:
        if role and role not in CODE_ROLES:
            return "deny", f"{role} does not run {binary}."
        return "approve", binary
    if binary in SHELL_READ:
        if binary == "find" and any(arg in {"-delete", "-exec", "-execdir"} for arg in argv):
            return "deny", "Refusing find that changes files."
        if binary in {"cat", "head", "tail"}:
            for arg in argv[1:]:
                if not arg.startswith("-") and _sensitive(arg):
                    return "deny", "Refusing to read a secret."
        return "approve", binary
    if not role:
        return "approve", binary
    return "deny", f"'{binary}' is not something the {role} role runs."


def _factory_script(argv: list[str]) -> str | None:
    for arg in argv:
        path = Path(arg)
        if path.name not in SCRIPT_ROLES:
            continue
        text = arg.replace("\\", "/")
        if "scripts/" in text or text.startswith("./scripts/") or path.name == arg and "scripts" in path.parts:
            return path.name
        if text.startswith("scripts/") or "/scripts/" in text:
            return path.name
    return None


def _redirects(segment: str) -> bool:
    return bool(re.search(r"(?:^|[^>])>{1,2}\s*\S", segment))


def _ref_name(arg: str) -> str:
    name = arg.split(":")[-1]
    if name.startswith("refs/heads/"):
        name = name[len("refs/heads/") :]
    if name.startswith("origin/"):
        name = name[len("origin/") :]
    return name


def _merges_main(args: list[str]) -> bool:
    return any(not arg.startswith("-") and _ref_name(arg) == "main" for arg in args[1:])


def _new_branch_name(args: list[str]) -> str:
    for flag in ("-b", "-c"):
        if flag in args:
            index = args.index(flag)
            if index + 1 < len(args):
                return args[index + 1]
    return ""


def _decide_git(args: list[str], role: str, root: Path) -> tuple[str, str]:
    if not args:
        return "deny", "git needs a subcommand."
    sub = args[0]
    if sub == "push":
        reason = _push_forbidden(args, role, root)
        if reason:
            return "deny", reason
        if role in {"", "implementer", "orchestrator"} or role in CODE_ROLES:
            return "approve", "git push"
        return "deny", f"{role} does not push."
    if sub == "reset":
        return "deny", "Refusing git reset."
    if sub == "branch" and any(arg in {"-d", "-D"} or arg.startswith("--delete") for arg in args):
        return "deny", "Branches are kept. Refusing a branch delete."
    if sub in {"merge", "pull"} and _merges_main(args):
        return "deny", "main is never merged into another branch."
    if sub == "merge":
        if role != "orchestrator":
            return "deny", "Only the orchestrator merges."
        sources = [_ref_name(arg) for arg in args[1:] if not arg.startswith("-")]
        if not sources:
            return "deny", "Name the branch to merge."
        for name in sources:
            if not (name.startswith("feature/") or name.startswith("release-rc-")):
                return "deny", f"The orchestrator merges feature and release branches, not {name}."
        return "approve", "git merge"
    if sub == "tag":
        if role != "orchestrator":
            return "deny", "Only the orchestrator tags."
        return "approve", "git tag"
    if sub in {"checkout", "switch"} and _new_branch_name(args):
        name = _new_branch_name(args)
        if name.startswith("release-rc-"):
            if role != "orchestrator":
                return "deny", "Only the orchestrator cuts a release branch."
            return "approve", name
        if name.startswith("feature/"):
            if role not in {"implementer", ""}:
                return "deny", f"{role or 'this session'} does not create feature branches."
            if role == "":
                return "deny", "Feature branches are created by scripts/claim."
            return "approve", name
        return "deny", f"Refusing to create {name or 'a branch'}."
    if role == "orchestrator":
        if sub in {"commit", "add"}:
            return "deny", "The orchestrator merges. It does not commit product changes."
        if sub in GIT_READ or sub in {"branch", "checkout", "switch", "stash"}:
            return "approve", f"git {sub}"
        return "deny", f"git {sub} is outside the orchestrator role."
    if role and role not in CODE_ROLES:
        if sub in GIT_READ or sub in {"branch", "checkout", "switch"}:
            return "approve", f"git {sub}"
        return "deny", f"{role} does not run git {sub}."
    branch = _current_branch(root)
    if sub in {"commit", "add"} and branch in PROTECTED_BRANCHES:
        return "deny", f"Refusing git {sub} on {branch}."
    if sub == "rebase" and role == "implementer" and not branch.startswith("feature/"):
        return "deny", "Rebase a feature branch onto ci. Do not rebase a release branch."
    if sub in {"commit", "add", "checkout", "switch", "rebase", "stash", "branch"} or sub in GIT_READ:
        if sub == "commit" and role == "implementer" and not (
            branch.startswith("feature/") or branch.startswith("release-rc-")
        ):
            return "deny", "The implementer commits on a feature branch, or on the release branch for a fix."
        return "approve", f"git {sub}"
    if not role:
        return "approve", f"git {sub}"
    return "deny", f"git {sub} is outside the implementer role."


def _push_forbidden(args: list[str], role: str, root: Path) -> str | None:
    if any(arg in {"-f", "--force", "--force-with-lease"} or arg.startswith("+") for arg in args):
        return "Refusing a force push."
    if any(arg in {"--delete", "-d"} for arg in args):
        return "Refusing a branch delete."
    specs = []
    for arg in args[1:]:
        if arg.startswith("-"):
            continue
        specs.append(arg)
    refs = specs[1:] if len(specs) >= 2 and "/" not in specs[0] and ":" not in specs[0] else specs
    if not refs:
        branch = _current_branch(root)
        if branch in PROTECTED_BRANCHES and role != "orchestrator":
            return f"Refusing a push of {branch}."
        return None
    for ref in refs:
        name = _ref_name(ref)
        if name == "HEAD":
            name = _current_branch(root)
        if name in PROTECTED_BRANCHES and role != "orchestrator":
            return f"Refusing a push to {name}."
    return None


def _current_branch(root: Path) -> str:
    try:
        done = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return ""
    if done.returncode != 0:
        return ""
    return done.stdout.strip()


def _decide_gh(args: list[str], role: str) -> tuple[str, str]:
    if not args:
        return "deny", "gh needs a subcommand."
    if args[0] == "api":
        if args[1:] in (["user"], ["user", "--jq", ".login"]):
            return "approve", "gh api user"
        return "deny", "gh api is limited to reading the current login."
    if args[0] == "pr" and len(args) > 1 and args[1] == "merge":
        if role != "orchestrator":
            return "deny", "Only the orchestrator merges pull requests."
        if "--squash" in args or "--rebase" in args:
            return "deny", "Merges use a merge commit. No squash and no rebase merge."
        return "approve", "gh pr merge"
    if role == "reviewer" and args[:2] == ["pr", "review"] and "--approve" in args:
        return "deny", "Approval is the approved label, not a pull-request approval flag."
    if role and role != "implementer" and args[:2] == ["pr", "create"]:
        return "deny", f"{role} does not open pull requests."
    if args[0] == "issue" and len(args) > 1 and args[1] == "edit":
        added = set(_flag_values(args, "--add-label"))
        removed = set(_flag_values(args, "--remove-label"))
        if role:
            extra = added - LABEL_ADD[role]
            if extra:
                return "deny", f"{role} cannot add {', '.join(sorted(extra))}."
            extra_rm = removed - LABEL_REMOVE[role]
            if extra_rm:
                return "deny", f"{role} cannot remove {', '.join(sorted(extra_rm))}."
        return "approve", "gh issue edit"
    if args[0] in {"issue", "pr", "run", "label", "auth"}:
        return "approve", f"gh {args[0]}"
    if not role:
        return "approve", f"gh {args[0]}"
    return "deny", f"gh {' '.join(args[:2])} is outside the {role} role."


def _flag_values(args: list[str], flag: str) -> list[str]:
    values: list[str] = []
    index = 0
    while index < len(args):
        arg = args[index]
        if arg == flag and index + 1 < len(args):
            values.extend(part.strip() for part in args[index + 1].split(",") if part.strip())
            index += 2
            continue
        if arg.startswith(flag + "="):
            values.extend(part.strip() for part in arg.split("=", 1)[1].split(",") if part.strip())
        index += 1
    return values


def split_shell(command: str) -> list[str]:
    """Split a command on &&, ||, ;, and | without breaking quotes."""
    parts: list[str] = []
    buf: list[str] = []
    quote: str | None = None
    index = 0
    while index < len(command):
        char = command[index]
        if quote:
            buf.append(char)
            if char == quote and (index == 0 or command[index - 1] != "\\"):
                quote = None
            index += 1
            continue
        if char in {"'", '"'}:
            quote = char
            buf.append(char)
            index += 1
            continue
        if char in {"\n", ";"}:
            parts.append("".join(buf).strip())
            buf = []
            index += 1
            continue
        two = command[index : index + 2]
        if two in {"&&", "||"} or char == "|":
            parts.append("".join(buf).strip())
            buf = []
            index += 2 if two in {"&&", "||"} else 1
            continue
        buf.append(char)
        index += 1
    if quote:
        raise ValueError("Unbalanced quotes.")
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return [part for part in parts if part]


def emit(verdict: str, reason: str) -> int:
    if verdict == "approve":
        json.dump({"decision": "approve", "reason": reason}, sys.stdout)
        sys.stdout.write("\n")
        return 0
    json.dump({"decision": "deny", "reason": reason}, sys.stdout)
    sys.stdout.write("\n")
    sys.stderr.write(reason + "\n")
    return 2


def main() -> None:
    try:
        raw = sys.stdin.read()
        if not raw.strip():
            raise SystemExit(emit("deny", "Hook received no tool call."))
        verdict, reason = decide(json.loads(raw))
    except SystemExit:
        raise
    except Exception as exc:
        raise SystemExit(emit("deny", f"Guard error, refusing the call: {type(exc).__name__}: {exc}"))
    raise SystemExit(emit(verdict, reason))


if __name__ == "__main__":
    main()
