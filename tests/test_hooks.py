"""Git hooks refuse a direct push to main and a subject with no prefix."""

from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return done.stdout.strip()


def init(repo: Path) -> None:
    repo.mkdir()
    subprocess.check_call(["git", "init", "-q", "-b", "main", str(repo)])
    for key, value in (("user.email", "dev@example.com"), ("user.name", "Dev")):
        git(repo, "config", key, value)
    (repo / "README.md").write_text("base\n")
    git(repo, "add", "README.md")
    git(repo, "commit", "-q", "-m", "feat: base")


class HookTests(unittest.TestCase):
    def test_pre_push_blocks_a_non_merge_and_allows_a_release_merge(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            init(repo)
            parent = git(repo, "rev-parse", "HEAD")
            (repo / "README.md").write_text("change\n")
            git(repo, "commit", "-q", "-am", "feat: change")
            child = git(repo, "rev-parse", "HEAD")
            blocked = subprocess.run(
                ["bash", str(ROOT / ".githooks" / "pre-push")],
                input=f"refs/heads/main {child} refs/heads/main {parent}\n",
                cwd=repo,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(blocked.returncode, 0, blocked.stderr + blocked.stdout)

            git(repo, "checkout", "-q", "-b", "release-rc-1")
            git(repo, "commit", "-q", "--allow-empty", "-m", "feat: rc")
            git(repo, "checkout", "-q", "main")
            git(repo, "merge", "--no-ff", "release-rc-1", "-m", "Merge release-rc-1")
            merge = git(repo, "rev-parse", "HEAD")
            allowed = subprocess.run(
                ["bash", str(ROOT / ".githooks" / "pre-push")],
                input=f"refs/heads/main {merge} refs/heads/main {parent}\n",
                cwd=repo,
                capture_output=True,
                text=True,
            )
            self.assertEqual(allowed.returncode, 0, allowed.stdout + allowed.stderr)

    def test_pre_push_refuses_main_merged_into_ci(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            init(repo)
            base = git(repo, "rev-parse", "HEAD")
            git(repo, "branch", "ci")
            (repo / "README.md").write_text("on main\n")
            git(repo, "commit", "-q", "-am", "feat: on main")
            git(repo, "checkout", "-q", "ci")
            git(repo, "merge", "--no-ff", "main", "-m", "Merge branch 'main' into ci")
            tip = git(repo, "rev-parse", "HEAD")
            blocked = subprocess.run(
                ["bash", str(ROOT / ".githooks" / "pre-push")],
                input=f"refs/heads/ci {tip} refs/heads/ci {base}\n",
                cwd=repo,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(blocked.returncode, 0, blocked.stdout + blocked.stderr)
            self.assertIn("never merged", blocked.stdout)

            git(repo, "checkout", "-q", "-b", "release-rc-2", base)
            git(repo, "commit", "-q", "--allow-empty", "-m", "fix: on release")
            git(repo, "checkout", "-q", "ci")
            git(repo, "reset", "--hard", base)
            git(repo, "merge", "--no-ff", "release-rc-2", "-m", "Merge branch 'release-rc-2' into ci")
            allowed_tip = git(repo, "rev-parse", "HEAD")
            allowed = subprocess.run(
                ["bash", str(ROOT / ".githooks" / "pre-push")],
                input=f"refs/heads/ci {allowed_tip} refs/heads/ci {base}\n",
                cwd=repo,
                capture_output=True,
                text=True,
            )
            self.assertEqual(allowed.returncode, 0, allowed.stdout + allowed.stderr)

    def test_commit_msg_accepts_an_issue_or_a_conventional_prefix(self):
        import tempfile

        hook = ROOT / ".githooks" / "commit-msg"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "msg"
            path.write_text("feat: add search\n")
            self.assertEqual(subprocess.run(["bash", str(hook), str(path)]).returncode, 0)
            path.write_text("#12: add search\n")
            self.assertEqual(subprocess.run(["bash", str(hook), str(path)]).returncode, 0)
            path.write_text("wip stuff\n")
            bad = subprocess.run(["bash", str(hook), str(path)], capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)


if __name__ == "__main__":
    unittest.main()
