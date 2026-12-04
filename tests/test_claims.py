"""Claim, release, expiry, and gate signals against a fake gh."""

from __future__ import annotations

import json
import os
import subprocess
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FAKE_GH = textwrap.dedent(
    '''\
    #!/usr/bin/env python3
    import json, os, sys
    from pathlib import Path
    state_path = Path(os.environ["GH_STATE"])
    log_path = Path(os.environ["GH_LOG"])
    state = json.loads(state_path.read_text())
    args = sys.argv[1:]
    log_path.write_text(log_path.read_text() + json.dumps(args) + "\\n")

    def save():
        state_path.write_text(json.dumps(state))

    def fields_of(flag="--json"):
        if flag not in args:
            return []
        return args[args.index(flag) + 1].split(",")

    def shape(number, fields):
        issue = state["issues"][str(number)]
        out = {}
        for field in fields:
            if field == "number":
                out[field] = int(number)
            elif field == "assignees":
                out[field] = [{"login": login} for login in issue["assignees"]]
            elif field == "labels":
                out[field] = [{"name": name} for name in issue["labels"]]
            elif field == "comments":
                out[field] = [{"body": body} for body in issue["comments"]]
            else:
                out[field] = issue.get(field, "")
        return out

    def flag_values(flag):
        values = []
        index = 0
        while index < len(args):
            if args[index] == flag and index + 1 < len(args):
                values.append(args[index + 1])
                index += 2
                continue
            index += 1
        return values

    if args[:3] == ["api", "user", "--jq"] and args[3] == ".login":
        print(state["login"])
    elif args[:2] == ["issue", "view"]:
        print(json.dumps(shape(args[2], fields_of())))
    elif args[:2] == ["issue", "list"]:
        assignee = None
        if "--assignee" in args:
            who = args[args.index("--assignee") + 1]
            assignee = state["login"] if who == "@me" else who
        rows = []
        for number, issue in state["issues"].items():
            if assignee is not None and assignee not in issue["assignees"]:
                continue
            rows.append(shape(number, fields_of()))
        print(json.dumps(rows))
    elif args[:2] == ["issue", "edit"]:
        issue = state["issues"][str(args[2])]
        for login in flag_values("--add-assignee"):
            if login not in issue["assignees"]:
                issue["assignees"].append(login)
        for login in flag_values("--remove-assignee"):
            issue["assignees"] = [item for item in issue["assignees"] if item != login]
        for name in flag_values("--remove-label"):
            issue["labels"] = [item for item in issue["labels"] if item != name]
        for name in flag_values("--add-label"):
            if name not in issue["labels"]:
                issue["labels"].append(name)
        save()
    elif args[:2] == ["issue", "comment"]:
        body = args[args.index("--body") + 1]
        state["issues"][str(args[2])]["comments"].append(body)
        save()
    elif args[:2] == ["label", "create"]:
        state.setdefault("created", []).append(args)
        save()
        print("created")
    else:
        sys.stderr.write("unhandled gh " + " ".join(args) + "\\n")
        sys.exit(3)
    '''
)


def git(repo: Path, *args: str) -> None:
    subprocess.check_call(["git", "-C", str(repo), *args], stdout=subprocess.DEVNULL)


class ClaimTests(unittest.TestCase):
    def setUp(self):
        import tempfile

        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.repo = base / "repo"
        self.remote = base / "remote.git"
        self.bin = base / "bin"
        self.bin.mkdir()
        gh = self.bin / "gh"
        gh.write_text(FAKE_GH)
        gh.chmod(0o755)
        self.state_path = base / "state.json"
        self.log_path = base / "gh.log"
        self.log_path.write_text("")
        subprocess.check_call(["git", "init", "--bare", "-q", "-b", "ci", str(self.remote)])
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "ci")
        git(self.repo, "config", "user.email", "dev@example.com")
        git(self.repo, "config", "user.name", "Dev")
        (self.repo / "README.md").write_text("base\n")
        git(self.repo, "add", "README.md")
        git(self.repo, "commit", "-q", "-m", "chore: base")
        git(self.repo, "remote", "add", "origin", str(self.remote))
        git(self.repo, "push", "-q", "-u", "origin", "ci")
        self.env = os.environ.copy()
        self.env["PATH"] = f"{self.bin}:{self.env['PATH']}"
        self.env["FACTORY_ROOT"] = str(self.repo)
        self.env["GH_STATE"] = str(self.state_path)
        self.env["GH_LOG"] = str(self.log_path)
        self.write_state()

    def write_state(self, **issues):
        if not issues:
            issues = {
                "12": {
                    "title": "Add search",
                    "state": "OPEN",
                    "assignees": [],
                    "labels": ["ready"],
                    "comments": [],
                }
            }
        self.state_path.write_text(json.dumps({"login": "octocat", "issues": issues}))

    def state(self):
        return json.loads(self.state_path.read_text())

    def invoke(self, *args, env=None):
        return subprocess.run(
            [str(ROOT / "scripts" / args[0]), *args[1:]],
            cwd=self.repo,
            env=env or self.env,
            capture_output=True,
            text=True,
        )

    def test_claim_assigns_and_pushes_the_feature_branch(self):
        done = self.invoke("claim", "12", "add-search")
        self.assertEqual(done.returncode, 0, done.stderr + done.stdout)
        issue = self.state()["issues"]["12"]
        self.assertEqual(issue["assignees"], ["octocat"])
        self.assertEqual(issue["labels"], ["claimed"])
        self.assertTrue(any(body.startswith("Claimed at ") for body in issue["comments"]))
        heads = subprocess.check_output(
            ["git", "-C", str(self.remote), "branch", "--list", "feature/12/add-search"],
            text=True,
        )
        self.assertIn("feature/12/add-search", heads)

    def test_claim_rolls_back_when_the_push_cannot_finish(self):
        env = self.env.copy()
        # No origin in a second repo: fetch fails after the assignment.
        bare = Path(self.tmp.name) / "orphan"
        bare.mkdir()
        git(bare, "init", "-q", "-b", "ci")
        git(bare, "config", "user.email", "dev@example.com")
        git(bare, "config", "user.name", "Dev")
        (bare / "README.md").write_text("base\n")
        git(bare, "add", "README.md")
        git(bare, "commit", "-q", "-m", "chore: base")
        env["FACTORY_ROOT"] = str(bare)
        done = self.invoke("claim", "12", "add-search", env=env)
        self.assertNotEqual(done.returncode, 0, done.stdout)
        issue = self.state()["issues"]["12"]
        self.assertEqual(issue["assignees"], [])
        self.assertIn("ready", issue["labels"])
        self.assertNotIn("claimed", issue["labels"])

    def test_a_second_claim_is_refused(self):
        self.write_state(
            **{
                "9": {
                    "title": "Older",
                    "state": "OPEN",
                    "assignees": ["octocat"],
                    "labels": ["claimed"],
                    "comments": [],
                },
                "12": {
                    "title": "Add search",
                    "state": "OPEN",
                    "assignees": [],
                    "labels": ["ready"],
                    "comments": [],
                },
            }
        )
        done = self.invoke("claim", "12", "add-search")
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("already hold", done.stderr)
        self.assertEqual(self.state()["issues"]["12"]["assignees"], [])

    def test_stale_claim_returns_to_the_queue(self):
        self.write_state(
            **{
                "4": {
                    "title": "Old work",
                    "state": "OPEN",
                    "assignees": ["octocat"],
                    "labels": ["in-progress"],
                    "comments": ["Claimed at 2020-01-01T00:00:00Z by octocat on feature/4/old."],
                }
            }
        )
        env = self.env.copy()
        env["CLAIM_NOW"] = "2020-01-01T03:00:00Z"
        done = self.invoke("release", "--stale", env=env)
        self.assertEqual(done.returncode, 0, done.stderr + done.stdout)
        issue = self.state()["issues"]["4"]
        self.assertEqual(issue["assignees"], [])
        self.assertIn("ready", issue["labels"])
        self.assertNotIn("in-progress", issue["labels"])

    def test_a_fresh_claim_is_kept(self):
        self.write_state(
            **{
                "4": {
                    "title": "Current",
                    "state": "OPEN",
                    "assignees": ["octocat"],
                    "labels": ["claimed"],
                    "comments": ["Claimed at 2020-01-01T00:00:00Z by octocat on feature/4/now."],
                }
            }
        )
        env = self.env.copy()
        env["CLAIM_NOW"] = "2020-01-01T00:30:00Z"
        done = self.invoke("release", "--stale", env=env)
        self.assertEqual(done.returncode, 0, done.stderr + done.stdout)
        self.assertIn("still inside", done.stdout)
        self.assertEqual(self.state()["issues"]["4"]["assignees"], ["octocat"])

    def test_mark_gate_and_poll(self):
        self.write_state(
            **{
                "12": {
                    "title": "Add search",
                    "state": "OPEN",
                    "assignees": ["octocat"],
                    "labels": ["in-progress"],
                    "comments": [],
                }
            }
        )
        env = self.env.copy()
        env["ISSUE"] = "12"
        done = subprocess.run(
            [str(ROOT / "scripts" / "mark-gate"), "failure"],
            cwd=self.repo,
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        issue = self.state()["issues"]["12"]
        self.assertIn("gates-failed", issue["labels"])
        self.assertNotIn("in-progress", issue["labels"])
        self.assertTrue(issue["comments"])

        self.write_state(
            **{
                "3": {
                    "title": "Shape me",
                    "state": "OPEN",
                    "assignees": [],
                    "labels": ["needs-triage"],
                    "comments": [],
                }
            }
        )
        polled = self.invoke("poll-signals", "--role", "triage")
        self.assertEqual(polled.returncode, 0, polled.stderr)
        self.assertIn("role=triage issue=3", polled.stdout)


class LabelTests(unittest.TestCase):
    def test_setup_labels_dry_run_lists_every_signal(self):
        done = subprocess.run(
            [str(ROOT / "scripts" / "setup-labels"), "--dry-run"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        for name in ("needs-triage", "ready", "claimed", "in-progress", "gates-failed", "needs-review", "needs-human", "approved"):
            self.assertIn(name, done.stdout)


if __name__ == "__main__":
    unittest.main()
