import copy
import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path

from src.autopublish_readiness import check, CONFIG


class AutoPublishReadinessTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
        self.config = json.loads(CONFIG.read_text(encoding="utf-8"))

    def evaluate(self, config):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "channels.json"
            path.write_text(json.dumps(config), encoding="utf-8")
            return check(path, now=self.now)

    def test_verified_buffer_channels_are_ready_and_use_distinct_creatives(self):
        result = self.evaluate(self.config)
        self.assertTrue(result["ready"], result["blockers"])
        self.assertTrue(result["schedule_valid"])
        self.assertEqual(result["max_posts_rolling_24h_combined"], 5)
        slots = {x["handle"]: x["local_times"] for x in self.config["schedule"]["channels"]}
        self.assertEqual(slots["erco227"], ["08:00", "13:00", "19:00"])
        self.assertEqual(slots["dy3ko4nveu0o"], ["10:00", "15:00"])
        self.assertFalse(result["publication_attempted"])
        self.assertTrue(result["channels"]["erco227"]["upload_end_to_end_tested"])
        self.assertTrue(result["channels"]["dy3ko4nveu0o"]["upload_end_to_end_tested"])

    def test_wrong_buffer_channel_id_blocks_readiness(self):
        config = copy.deepcopy(self.config)
        config["channels"][0]["buffer_channel_id"] = "wrong-channel"
        result = self.evaluate(config)
        self.assertFalse(result["ready"])
        self.assertIn("BUFFER_CHANNEL_NOT_VERIFIED:erco227", result["blockers"])

    def test_stale_publication_evidence_blocks_readiness(self):
        config = copy.deepcopy(self.config)
        config["channels"][0]["last_verified_at"] = (self.now - timedelta(days=8)).isoformat()
        result = self.evaluate(config)
        self.assertFalse(result["ready"])
        self.assertIn("RECENT_PUBLICATION_EVIDENCE_REQUIRED:erco227", result["blockers"])

    def test_same_video_on_both_channels_is_rejected(self):
        config = copy.deepcopy(self.config)
        config["schedule"]["same_video_two_channels"] = True
        result = self.evaluate(config)
        self.assertFalse(result["schedule_valid"])
        self.assertIn("INVALID_SCHEDULE_OR_CHANNEL_MAPPING", result["blockers"])

    def test_missing_local_times_is_rejected(self):
        config = copy.deepcopy(self.config)
        config["schedule"]["channels"][1]["local_times"] = []
        result = self.evaluate(config)
        self.assertFalse(result["schedule_valid"])

    def test_schedule_cannot_exceed_or_underfill_budget(self):
        config = copy.deepcopy(self.config)
        config["schedule"]["channels"][1]["local_times"].append("21:00")
        result = self.evaluate(config)
        self.assertFalse(result["schedule_valid"])

    def test_invalid_local_time_is_rejected(self):
        config = copy.deepcopy(self.config)
        config["schedule"]["channels"][0]["local_times"][0] = "25:75"
        result = self.evaluate(config)
        self.assertFalse(result["schedule_valid"])

    def test_more_than_worker_budget_is_rejected(self):
        config = copy.deepcopy(self.config)
        config["schedule"]["max_posts_rolling_24h_combined"] = 6
        result = self.evaluate(config)
        self.assertFalse(result["schedule_valid"])


if __name__ == "__main__":
    unittest.main()
