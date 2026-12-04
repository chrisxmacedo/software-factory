"""Seatbelt for harness/scripts/guard_authority.py."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "harness" / "scripts" / "guard_authority.py"


def load():
    spec = importlib.util.spec_from_file_location("guard_authority", GUARD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GUARD_MOD = load()


def decide(tool, payload, role="", root=None):
    event = {"tool_name": tool, "tool_input": payload}
    if role:
        event["agent_type"] = role
    return GUARD_MOD.decide(event, root or ROOT)


class GuardTests(unittest.TestCase):
    def test_empty_stdin_fails_closed(self):
        done = subprocess.run([sys.executable, str(GUARD)], input=b"", capture_output=True)
        self.assertEqual(done.returncode, 2)
        self.assertIn(b"deny", done.stdout)

    def test_invalid_json_fails_closed(self):
        done = subprocess.run([sys.executable, str(GUARD)], input=b"{", capture_output=True)
        self.assertEqual(done.returncode, 2)

    def test_read_is_allowed_and_secrets_are_not(self):
        self.assertEqual(decide("Read", {"file_path": "README.md"})[0], "approve")
        self.assertEqual(decide("Read", {"file_path": ".env"})[0], "deny")
        self.assertEqual(decide("Read", {"file_path": ".env.example"})[0], "approve")

    def test_roles_cannot_edit_the_hook_or_code_they_do_not_own(self):
        self.assertEqual(decide("Write", {"file_path": "starters/api/src/main.py"}, "implementer")[0], "approve")
        self.assertEqual(decide("Write", {"file_path": "harness/scripts/guard_authority.py"}, "implementer")[0], "deny")
        self.assertEqual(decide("Write", {"file_path": "starters/api/src/main.py"}, "reviewer")[0], "deny")
        self.assertEqual(decide("Write", {"file_path": ".githooks/pre-push"}, "implementer")[0], "deny")

    def test_push_and_merge_are_blocked(self):
        self.assertEqual(decide("Bash", {"command": "git status"}, "implementer")[0], "approve")
        self.assertEqual(decide("Bash", {"command": "git push --force origin feature/1/slug"}, "implementer")[0], "deny")
        self.assertEqual(decide("Bash", {"command": "git push origin main"}, "implementer")[0], "deny")
        self.assertEqual(decide("Bash", {"command": "git push origin HEAD"}, "implementer")[0], "deny")
        self.assertEqual(decide("Bash", {"command": "git push -u origin feature/1/slug"}, "implementer")[0], "approve")
        self.assertEqual(decide("Bash", {"command": "gh pr merge 1"}, "implementer")[0], "deny")
        self.assertEqual(decide("Bash", {"command": "sudo true"})[0], "deny")

    def test_label_authority(self):
        self.assertEqual(
            decide("Bash", {"command": "gh issue edit 1 --add-label approved"}, "implementer")[0],
            "deny",
        )
        self.assertEqual(
            decide("Bash", {"command": "gh issue edit 1 --add-label ready --remove-label needs-triage"}, "triage")[0],
            "approve",
        )
        self.assertEqual(decide("Bash", {"command": "git commit -m 'feat: x'"}, "triage")[0], "deny")
        self.assertEqual(decide("Bash", {"command": "scripts/claim 1 slug"}, "implementer")[0], "approve")
        self.assertEqual(decide("Bash", {"command": "scripts/claim 1 slug"}, "triage")[0], "deny")

    def test_commit_on_main_is_denied_and_a_feature_branch_is_allowed(self):
        self.assertEqual(decide("Bash", {"command": "git commit -m 'feat: x'"}, "implementer")[0], "deny")
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            git = ["git", "-C", str(root)]
            subprocess.check_call(git + ["init", "-q", "-b", "feature/1/slug"])
            subprocess.check_call(git + ["config", "user.email", "dev@example.com"])
            subprocess.check_call(git + ["config", "user.name", "Dev"])
            (root / "README.md").write_text("hello\n")
            subprocess.check_call(git + ["add", "README.md"])
            subprocess.check_call(git + ["commit", "-q", "-m", "feat: base"])
            verdict, _reason = decide("Bash", {"command": "git commit -m 'feat: more'"}, "implementer", root)
            self.assertEqual(verdict, "approve")

    def test_a_role_does_not_spawn_and_quotes_must_balance(self):
        event = {"tool_name": "Agent", "tool_input": {"subagent_type": "implementer"}, "agent_type": "triage"}
        self.assertEqual(GUARD_MOD.decide(event, ROOT)[0], "deny")
        self.assertEqual(decide("Bash", {"command": "echo 'unterminated"}, "implementer")[0], "deny")

    def test_emit_approve_is_json(self):
        raw = subprocess.run(
            [sys.executable, str(GUARD)],
            input=json.dumps({"tool_name": "Read", "tool_input": {"file_path": "README.md"}}).encode(),
            capture_output=True,
            check=False,
        )
        self.assertEqual(raw.returncode, 0)
        self.assertEqual(json.loads(raw.stdout)["decision"], "approve")


if __name__ == "__main__":
    unittest.main()
