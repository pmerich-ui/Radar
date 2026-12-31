import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch

from src.production_health import record


SLOT_08_CET = "2026-12-31T07:17:00+00:00"
SLOT_10_CET = "2026-12-31T09:17:00+00:00"


class ProductionHealthRegressionTests(unittest.TestCase):
    def run_record(self, event, history, stored_counter, last_schedule=None, now=None, delivery_status="NO_APPROVED_MEDIA"):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / "repo"
        runner = Path(tmp.name) / "runner"
        (root / "state").mkdir(parents=True)
        (root / "ready").mkdir(parents=True)
        (root / "ready/receipt.json").write_text('{"affiliate_ad":false}')
        runner.mkdir()
        (runner / "catalog-synced.flag").touch()
        (runner / "media-result.json").write_text('{"images_rendered":0}')
        (runner / "delivery-result.json").write_text(json.dumps({"status": delivery_status}))
        (root / "state/hourly-health.json").write_text(json.dumps({
            "history": history,
            "without_new_schedule": stored_counter,
            "last_schedule": last_schedule
        }))
        now = now or datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
        env = {"RUNNER_TEMP": str(runner), "GITHUB_EVENT_NAME": event, "GITHUB_RUN_ID": "regression"}
        with patch("src.production_health.git") as git, patch.dict("os.environ", env):
            git.return_value.stdout = "0"
            record(root, now)
        return json.loads((root / "state/hourly-health.json").read_text())

    def test_workflow_run_does_not_inflate_schedule_counter(self):
        history = [
            {"event": "schedule", "at": SLOT_08_CET, "delivery": "NO_APPROVED_MEDIA"},
            {"event": "workflow_run", "at": "2026-12-31T08:30:00+00:00", "delivery": "NO_APPROVED_MEDIA"},
            {"event": "schedule", "at": SLOT_10_CET, "delivery": "NO_APPROVED_MEDIA"},
        ]
        state = self.run_record("workflow_run", history, 67)
        self.assertEqual(state["without_new_schedule"], 2)

    def test_legacy_counter_rebuilt_from_actual_slot_history(self):
        history = [{"event": "schedule", "at": SLOT_08_CET, "delivery": "NO_APPROVED_MEDIA"}
                   for _ in range(22)]
        state = self.run_record("schedule", history, 67)
        self.assertEqual(state["without_new_schedule"], 23)

    def test_24_idle_slots_warn_but_do_not_fail_publisher_health(self):
        history = [{"event": "schedule", "at": SLOT_08_CET, "delivery": "NO_APPROVED_MEDIA"}
                   for _ in range(23)]
        state = self.run_record("schedule", history, 67)
        self.assertEqual(state["without_new_schedule"], 24)

    def test_off_slot_hourly_run_does_not_increment_idle_slot_count(self):
        history = [{"event": "schedule", "at": SLOT_08_CET, "delivery": "NO_APPROVED_MEDIA"}]
        off_slot = datetime(2026, 12, 31, 8, 17, tzinfo=timezone.utc)  # 09:17 CET
        state = self.run_record("schedule", history, 67, now=off_slot)
        self.assertEqual(state["without_new_schedule"], 1)
        self.assertFalse(state["history"][-1]["scheduled"])

    def test_successful_workflow_followup_resets_idle_slot_counter(self):
        history = [
            {"event": "schedule", "at": SLOT_08_CET, "delivery": "NO_APPROVED_MEDIA"},
            {"event": "workflow_run", "at": SLOT_10_CET, "delivery": "SCHEDULED"},
        ]
        state = self.run_record("workflow_run", history, 67)
        self.assertEqual(state["without_new_schedule"], 0)

    def test_manual_dispatch_does_not_reset_scheduled_slot_counter_or_timestamp(self):
        history = [{"event": "schedule", "at": SLOT_08_CET, "delivery": "NO_APPROVED_MEDIA"}]
        last = "2026-12-31T07:17:00+00:00"
        manual_time = datetime(2026, 12, 31, 10, 17, tzinfo=timezone.utc)
        state = self.run_record("workflow_dispatch", history, 1, last,
                                now=manual_time, delivery_status="SCHEDULED")
        self.assertEqual(state["without_new_schedule"], 1)
        self.assertEqual(state["last_schedule"], last)

    def test_successful_workflow_followup_updates_last_scheduled_slot(self):
        history = [{"event": "schedule", "at": SLOT_08_CET, "delivery": "NO_APPROVED_MEDIA"}]
        now = datetime(2026, 12, 31, 12, 0, tzinfo=timezone.utc)  # 13:00 CET
        state = self.run_record("workflow_run", history, 1, SLOT_08_CET,
                                now=now, delivery_status="SCHEDULED")
        self.assertEqual(state["without_new_schedule"], 0)
        self.assertEqual(state["last_schedule"], now.isoformat())

    def test_previous_schedule_not_workflow_followup_drives_gap(self):
        now = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
        history = [{"event": "workflow_run", "at": (now-timedelta(minutes=5)).isoformat(),
                    "delivery": "NO_APPROVED_MEDIA"}]
        state = self.run_record("schedule", history, 1,
                                (now-timedelta(hours=3)).isoformat(), now=now)
        self.assertTrue(state["history"][-1]["gap"])


if __name__ == "__main__":
    unittest.main()
