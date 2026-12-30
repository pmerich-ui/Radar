import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch

from src.production_health import record


class ProductionHealthRegressionTests(unittest.TestCase):
    def run_record(self, event, history, stored_counter, last_schedule=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / "repo"
        runner = Path(tmp.name) / "runner"
        (root / "state").mkdir(parents=True)
        runner.mkdir()
        (runner / "catalog-synced.flag").touch()
        (runner / "media-result.json").write_text('{"images_rendered":0}')
        (runner / "delivery-result.json").write_text('{"status":"NO_APPROVED_MEDIA"}')
        (root / "state/hourly-health.json").write_text(json.dumps({
            "history": history,
            "without_new_schedule": stored_counter,
            "last_schedule": last_schedule
        }))
        now = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
        env = {"RUNNER_TEMP": str(runner), "GITHUB_EVENT_NAME": event, "GITHUB_RUN_ID": "regression"}
        with patch("src.production_health.git") as git, patch.dict("os.environ", env):
            git.return_value.stdout = "0"
            record(root, now)
        return json.loads((root / "state/hourly-health.json").read_text())

    def test_workflow_run_does_not_inflate_schedule_counter(self):
        history = [
            {"scheduled": True, "delivery": "NO_APPROVED_MEDIA"},
            {"scheduled": False, "event": "workflow_run", "delivery": "NO_APPROVED_MEDIA"},
            {"scheduled": True, "delivery": "NO_APPROVED_MEDIA"},
        ]
        state = self.run_record("workflow_run", history, 67)
        self.assertEqual(state["without_new_schedule"], 2)

    def test_legacy_counter_rebuilt_from_history(self):
        history = [{"scheduled": True, "delivery": "NO_APPROVED_MEDIA"} for _ in range(22)]
        state = self.run_record("schedule", history, 67)
        self.assertEqual(state["without_new_schedule"], 23)

    def test_24_idle_runs_warn_but_do_not_fail_publisher_health(self):
        history = [{"scheduled": True, "delivery": "NO_APPROVED_MEDIA"} for _ in range(23)]
        state = self.run_record("schedule", history, 67)
        self.assertEqual(state["without_new_schedule"], 24)

    def test_previous_schedule_not_workflow_followup_drives_gap(self):
        now = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
        history = [{"scheduled": False, "event": "workflow_run", "at": (now-timedelta(minutes=5)).isoformat()}]
        state = self.run_record("schedule", history, 1, (now-timedelta(hours=3)).isoformat())
        self.assertTrue(state["history"][-1]["gap"])


if __name__ == "__main__":
    unittest.main()
