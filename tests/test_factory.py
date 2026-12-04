"""Docs, labels, links, and the words that must not appear in this repo."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", "node_modules", "outputs", "__pycache__", ".venv", "venv"}
LINK = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)\s]+)\)")
STATE = [
    "needs-triage",
    "ready",
    "claimed",
    "in-progress",
    "gates-failed",
    "needs-review",
    "needs-human",
    "approved",
    "rc-open",
    "rc-fixing",
    "rc-fix-validated",
    "promote-approved",
    "priority-urgent",
    "priority-high",
    "priority-normal",
    "priority-low",
]


def files():
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS or part == ".claude" for part in path.parts):
            continue
        if path.is_symlink():
            continue
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".svg"}:
            continue
        yield path


class FactoryTests(unittest.TestCase):
    def test_hook_fails_closed_and_agents_match(self):
        settings = json.loads((ROOT / "harness" / "claude" / "settings.json").read_text())
        commands = [
            hook["command"]
            for group in settings["hooks"]["PreToolUse"]
            for hook in group["hooks"]
        ]
        self.assertTrue(any("exit 2" in command for command in commands))
        for name in ("triage", "implementer", "reviewer", "escalation", "orchestrator"):
            self.assertTrue((ROOT / "agents" / f"{name}.md").is_file())
            linked = ROOT / ".claude" / "agents" / f"{name}.md"
            self.assertTrue(linked.exists(), linked)
            self.assertEqual(linked.resolve().read_text(), (ROOT / "agents" / f"{name}.md").read_text())

    def test_labels_match_the_protocol(self):
        text = (ROOT / "protocol" / "signals.md").read_text()
        headings = set(re.findall(r"^## ([a-z0-9-]+)$", text, re.M))
        names = set(re.findall(r"^-\s+name:\s+(\S+)", (ROOT / ".github" / "labels.yml").read_text(), re.M))
        self.assertEqual(names, set(STATE))
        self.assertEqual(headings, set(STATE))

    def test_relative_markdown_links_resolve(self):
        problems = []
        for path in files():
            if path.suffix != ".md":
                continue
            body = re.sub(r"```.*?```", "", path.read_text(errors="replace"), flags=re.S)
            for _label, target in LINK.findall(body):
                if re.match(r"^(?:[a-z]+:|#|\{|\$|<|~|/)", target):
                    continue
                relative = target.split("#", 1)[0]
                if relative and not (path.parent / relative).exists():
                    problems.append(f"{path.relative_to(ROOT)}: {target}")
        self.assertEqual(problems, [])

    def test_core_has_no_tracker_and_the_repo_has_no_employer_marker(self):
        trackers = [
            "ji" + "ra",
            "lin" + "ear",
            "sla" + "ck",
            "con" + "fluence",
            "atlas" + "sian",
            "clause" + "hub",
            "hearth" + "stone",
        ]
        marker = "".join(map(chr, (112, 104, 121, 115, 105, 99, 115)))
        problems = []
        for path in files():
            try:
                text = path.read_text(errors="strict")
            except (UnicodeDecodeError, OSError):
                continue
            lowered = text.lower()
            rel = path.relative_to(ROOT).as_posix()
            if marker in lowered:
                problems.append(f"{rel}: employer marker")
            if rel.startswith("optional/"):
                continue
            for word in trackers:
                if re.search(rf"\b{word}\b", text, re.I):
                    problems.append(f"{rel}: {word}")
        self.assertEqual(problems, [])


if __name__ == "__main__":
    unittest.main()
