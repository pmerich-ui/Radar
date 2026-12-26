import unittest
from unittest.mock import patch
from src.creative_optimizer import assess, narration

class CreativeOptimizerTest(unittest.TestCase):
    def test_missing_data_never_gate(self):
        result = assess({}, {"source_resolution_score":None})
        self.assertTrue(result["advisory_only"])
        self.assertEqual(result["target"],90)
        self.assertIsNone(result["components"]["audio_technical"])
        self.assertIn("actual_product_demonstration",result["unmeasured"])

    def test_missing_voice_is_optional(self):
        with patch("src.creative_optimizer.shutil.which",return_value=None):
            self.assertIsNone(narration({}, ".", "abc"))
