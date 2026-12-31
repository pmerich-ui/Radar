import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.coo_deal_pipeline import run


class CooDealPipelineDiagnosticsTests(unittest.TestCase):
    def test_safe_internal_error_code_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"AWIN_FEED_URL":"https://productdata.awin.com/feed"}):
            with patch("src.coo_deal_pipeline.download_and_audit", side_effect=ValueError("AWIN_INVALID_GZIP")):
                result = run(Path(tmp))
        self.assertEqual(result["error_code"], "AWIN_INVALID_GZIP")
        self.assertNotIn("feed", result)

    def test_exception_message_is_never_exposed(self):
        secret_url = "https://productdata.awin.com/feed?token=private"
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"AWIN_FEED_URL":secret_url}):
            with patch("src.coo_deal_pipeline.download_and_audit", side_effect=ValueError(secret_url)):
                result = run(Path(tmp))
        self.assertEqual(result["error_code"], "UNCLASSIFIED")
        self.assertNotIn("private", json.dumps(result))

    def test_arbitrary_uppercase_exception_is_not_treated_as_safe_code(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"AWIN_FEED_URL":"https://productdata.awin.com/feed"}):
            with patch("src.coo_deal_pipeline.download_and_audit", side_effect=ValueError("PRIVATE_API_TOKEN_123")):
                result = run(Path(tmp))
        self.assertEqual(result["error_code"], "UNCLASSIFIED")
        self.assertNotIn("PRIVATE_API_TOKEN", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
