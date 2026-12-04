"""Wake-ups, claim order, priority ageing, and repeated-failure issues."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import factory_queue
import factory_telemetry


class QueueTests(unittest.TestCase):
    def test_claim_order_is_priority_then_oldest(self):
        issues = [
            {"number": 2, "labels": [{"name": "ready"}, {"name": "priority-low"}], "assignees": [], "createdAt": "2020-01-01T00:00:00Z"},
            {"number": 9, "labels": [{"name": "ready"}, {"name": "priority-urgent"}], "assignees": [], "createdAt": "2020-02-01T00:00:00Z"},
            {"number": 3, "labels": [{"name": "ready"}, {"name": "priority-urgent"}], "assignees": [], "createdAt": "2020-01-02T00:00:00Z"},
        ]
        chosen = factory_queue.choose_issue(issues, "implementer", "")
        self.assertEqual(chosen["number"], 3)

    def test_age_raises_one_step_and_stops_at_urgent(self):
        self.assertEqual(factory_queue.next_priority({"ready", "priority-low"}, 49, 48), "priority-normal")
        self.assertIsNone(factory_queue.next_priority({"ready", "priority-low"}, 10, 48))
        self.assertIsNone(factory_queue.next_priority({"ready", "priority-urgent"}, 100, 48))

    def test_label_event_wakes_one_role(self):
        decision = factory_queue.decide_wake(
            "issues",
            {"action": "labeled", "label": {"name": "rc-fix-validated"}, "issue": {"number": 7}},
        )
        self.assertEqual(decision["role"], "orchestrator")
        self.assertEqual(decision["issue"], "7")
        human = factory_queue.decide_wake(
            "pull_request",
            {"action": "labeled", "label": {"name": "promote-approved"}, "pull_request": {"body": "Issue: #4"}},
        )
        self.assertEqual(human["role"], "orchestrator")
        self.assertEqual(human["issue"], "4")

    def test_failed_check_wakes_the_implementer(self):
        decision = factory_queue.decide_wake(
            "check_suite",
            {"action": "completed", "check_suite": {"conclusion": "failure", "pull_requests": []}},
        )
        self.assertEqual(decision["role"], "implementer")


class TelemetryTests(unittest.TestCase):
    def test_summary_and_duplicate_github_import(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            factory_telemetry.append_event(
                {"kind": "agent_run", "issue": 8, "role": "implementer", "ts": "2020-01-01T00:00:00Z", "result": "fail", "gate": "ci", "area": "ci/image-gates", "cost_usd": 0.2, "input_tokens": 10, "output_tokens": 4},
                root,
            )
            factory_telemetry.append_event(
                {"kind": "merge", "issue": 8, "dest": "main", "gate": "prod", "ts": "2020-01-01T01:00:00Z", "result": "pass"},
                root,
            )
            summary = factory_telemetry.summarise(factory_telemetry.read_events(factory_telemetry.log_path(root)))
            self.assertEqual(summary["cycles"][0]["seconds"], 3600)
            self.assertEqual(summary["cost_usd"], 0.2)
            first = factory_telemetry.append_event({"kind": "github", "github_run_id": "9", "gate": "ci", "result": "fail", "ts": "2020-01-02T00:00:00Z"}, root)
            second = factory_telemetry.append_event({"kind": "github", "github_run_id": "9", "gate": "ci", "result": "fail", "ts": "2020-01-02T00:00:00Z"}, root)
            self.assertTrue(first)
            self.assertFalse(second)

    def test_usage_is_read_from_the_headless_json(self):
        usage = factory_telemetry.usage_from_claude_log('noise\n{"usage": {"input_tokens": 3, "output_tokens": 5}, "total_cost_usd": 0.01}\n')
        self.assertEqual(usage["input_tokens"], 3)
        self.assertEqual(usage["cost_usd"], 0.01)

    def test_hot_spot_opens_once(self):
        events = [
            {"result": "fail", "area": "ci/image-gates", "ts": "2020-01-01T00:00:00Z", "issue": 1},
            {"result": "fail", "area": "ci/image-gates", "ts": "2020-01-02T00:00:00Z", "issue": 1},
            {"result": "fail", "area": "ci/image-gates", "ts": "2020-01-03T00:00:00Z", "issue": 2},
        ]
        groups = factory_queue.repeated_failures(events, 3)
        self.assertIn("ci/image-gates", groups)
        issue = factory_queue.hot_spot_issue("ci/image-gates", groups["ci/image-gates"])
        self.assertIn("needs-triage", issue["labels"])
        self.assertFalse(factory_queue.already_open("ci/image-gates", ["unrelated"]))
        self.assertTrue(factory_queue.already_open("ci/image-gates", [issue["body"]]))

    def test_telemetry_assertion_requires_traces_and_zero_errors(self):
        import tempfile

        spec = importlib.util.spec_from_file_location(
            "assert_telemetry", ROOT / "environments" / "tests" / "assert_telemetry.py"
        )
        checker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(checker)

        def service(name: str, error: bool = False) -> dict:
            return {
                "key": "service.name",
                "value": {"stringValue": name},
                "status": {"code": "STATUS_CODE_ERROR" if error else "STATUS_CODE_OK"},
            }

        metric = {"name": "factory.errors", "dataPoints": [{"asInt": "0"}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "traces.json"
            path.write_text(json.dumps([service("factory-api"), service("factory-web"), service("factory-worker"), metric]))
            self.assertEqual(checker.evaluate(Path(tmp)), [])
            path.write_text(json.dumps([service("factory-api", error=True), metric]))
            problems = checker.evaluate(Path(tmp))
            self.assertTrue(problems)


class WakeScriptTests(unittest.TestCase):
    def test_wake_script_prints_the_role(self):
        import os
        import subprocess
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            event = Path(tmp) / "event.json"
            event.write_text(json.dumps({"action": "labeled", "label": {"name": "needs-review"}, "issue": {"number": 15}}))
            env = os.environ.copy()
            env["GITHUB_EVENT_NAME"] = "issues"
            env["GITHUB_EVENT_PATH"] = str(event)
            done = subprocess.run([str(ROOT / "scripts" / "wake")], cwd=ROOT, env=env, capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("role=reviewer", done.stdout)
            self.assertIn("issue=15", done.stdout)


if __name__ == "__main__":
    unittest.main()
