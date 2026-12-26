import unittest
from unittest.mock import patch
from src import product_campaign as campaign

class PremiumNonblocking(unittest.TestCase):
    def test_optional_failure_falls_back(self):
        with patch.object(campaign, "_image_ad", side_effect=[RuntimeError("optional"), None]) as render:
            campaign.image_ad({}, None, 1, "unused")
            self.assertEqual(render.call_count, 2)
            self.assertTrue(render.call_args_list[0].kwargs["premium"])
            self.assertFalse(render.call_args_list[1].kwargs["premium"])

    def test_missing_score_is_advisory(self):
        self.assertIsNone(campaign.creative_quality_hint(None)["source_resolution_score"])
        self.assertTrue(campaign.creative_quality_hint(None)["advisory_only"])
