"""The legacy adapter must never repost one channel's asset to the other."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.buffer_second_channel import run_secondary
from src.publication_verifier import check_public_tiktok_url
from src.publication_evidence_store import _canonical


class SecondaryPublisherTests(unittest.TestCase):
    def test_legacy_same_asset_crosspost_is_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ready").mkdir()
            (root / "delivery-locks").mkdir()
            media = root / "ready/video.mp4"
            media.write_bytes(b"test-only")
            digest = hashlib.sha256(media.read_bytes()).hexdigest()
            (root / "ready/receipt.json").write_text(json.dumps({
                "sha256": digest,
                "channel_handle": "dy3ko4nveu0o",
                "affiliate_ad": True,
                "publication_authorized": True,
            }))
            (root / "delivery-locks" / (digest + ".json")).write_text(json.dumps({
                "sha256": digest, "status": "SCHEDULED", "post_id": "primary-post"
            }))
            with patch("src.buffer_second_channel.deliver") as delivery:
                self.assertEqual(run_secondary(root), "SECONDARY_DISTINCT_CREATIVE_REQUIRED")
                delivery.assert_not_called()
            self.assertFalse((root / "delivery-locks" / (digest + ".erco227.json")).exists())

    def test_urls_must_match_specific_account(self):
        a = "https://www.tiktok.com/@dy3ko4nveu0o/video/7718011201342541089"
        b = "https://www.tiktok.com/@erco227/video/7718031012860546337"
        self.assertEqual(_canonical(b, "erco227"), b)
        with self.assertRaises(ValueError):
            _canonical(b)
        with self.assertRaises(ValueError):
            _canonical(a, "erco227")
        self.assertFalse(check_public_tiktok_url(b, channel_handle="dy3ko4nveu0o"))


if __name__ == "__main__":
    unittest.main()
