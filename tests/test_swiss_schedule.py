import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from src.swiss_schedule import render_enabled, scheduled_local_hour


class SwissScheduleTests(unittest.TestCase):
    def test_winter_cet_maps_three_local_slots(self):
        now = datetime(2026, 1, 15, 8, tzinfo=ZoneInfo("Europe/Zurich"))
        self.assertEqual(scheduled_local_hour("0 7 * * *", now), 8)
        self.assertEqual(scheduled_local_hour("0 12 * * *", now), 13)
        self.assertEqual(scheduled_local_hour("0 18 * * *", now), 19)
        self.assertTrue(render_enabled("schedule", "0 7 * * *", now))

    def test_summer_cest_maps_three_local_slots(self):
        now = datetime(2026, 7, 15, 8, tzinfo=ZoneInfo("Europe/Zurich"))
        self.assertEqual(scheduled_local_hour("0 6 * * *", now), 8)
        self.assertEqual(scheduled_local_hour("0 11 * * *", now), 13)
        self.assertEqual(scheduled_local_hour("0 17 * * *", now), 19)
        self.assertTrue(render_enabled("schedule", "0 6 * * *", now))

    def test_wrong_season_utc_slot_is_skipped(self):
        winter = datetime(2026, 1, 15, 8, tzinfo=ZoneInfo("Europe/Zurich"))
        summer = datetime(2026, 7, 15, 8, tzinfo=ZoneInfo("Europe/Zurich"))
        self.assertFalse(render_enabled("schedule", "0 6 * * *", winter))
        self.assertFalse(render_enabled("schedule", "0 7 * * *", summer))
        self.assertFalse(render_enabled("schedule", "0 8 * * *", winter))

    def test_manual_dispatch_remains_enabled(self):
        now = datetime(2026, 1, 15, 8, tzinfo=ZoneInfo("Europe/Zurich"))
        self.assertTrue(render_enabled("workflow_dispatch", None, now))

    def test_naive_datetime_is_rejected(self):
        with self.assertRaises(ValueError):
            scheduled_local_hour("0 7 * * *", datetime(2026, 1, 15, 8))


if __name__ == "__main__":
    unittest.main()
