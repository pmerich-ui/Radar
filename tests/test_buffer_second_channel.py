"""A single durable publisher may serve both authorised TikTok channels safely."""
import hashlib
import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch
from src.buffer_second_channel import run_secondary, SECONDARY, _secondary_claims
from src.publication_verifier import read_claims, check_public_tiktok_url
from src.publication_evidence_store import _canonical


class SecondaryPublisherTests(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.root = Path(self.t.name)
        (self.root / "ready").mkdir()
        (self.root / "delivery-locks").mkdir()
        self.media = self.root / "ready/video.mp4"
        self.media.write_bytes(b"test-only")
        self.hash = hashlib.sha256(self.media.read_bytes()).hexdigest()
        self.evidence = {
            "sha256": self.hash, "channel_handle": "dy3ko4nveu0o",
            "approved_at": datetime.now(timezone.utc).isoformat(),
            "affiliate_ad": True, "caption": "Werbung | Produkt",
            **{k: True for k in ("rights_verified", "facts_verified", "publication_authorized",
                "price_verified", "delivery_verified", "affiliate_verified", "disclosure_verified")}
        }
        self.write_receipt()
        self.first = self.root / "delivery-locks" / (self.hash + ".json")
        self.first.write_text(json.dumps({"sha256": self.hash, "status": "SCHEDULED", "post_id": "primary-post"}))
        self.patcher = patch.dict("os.environ", {"BUFFER_API_KEY": "fixture"})
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def write_receipt(self):
        (self.root / "ready/receipt.json").write_text(json.dumps(self.evidence))

    def test_real_affiliate_requires_primary_success(self):
        self.first.unlink()
        with patch("src.buffer_second_channel.deliver") as delivery:
            self.assertEqual(run_secondary(self.root), "SECONDARY_PRIMARY_NOT_CONFIRMED")
            delivery.assert_not_called()

    def test_generic_content_not_cross_posted(self):
        self.evidence["affiliate_ad"] = False
        self.write_receipt()
        with patch("src.buffer_second_channel.deliver") as delivery:
            self.assertEqual(run_secondary(self.root), "SECONDARY_NOT_A_VERIFIED_AFFILIATE_AD")
            delivery.assert_not_called()

    def test_missing_affiliate_evidence_never_cross_posted(self):
        self.evidence["price_verified"] = False
        self.write_receipt()
        with patch("src.buffer_second_channel.deliver") as delivery:
            self.assertEqual(run_secondary(self.root), "SECONDARY_AFFILIATE_EVIDENCE_REQUIRED")
            delivery.assert_not_called()

    def test_existing_secondary_lock_prevents_repeat(self):
        (self.root / "delivery-locks" / (self.hash + ".erco227.json")).write_text("{}")
        with patch("src.buffer_second_channel.deliver") as delivery:
            self.assertEqual(run_secondary(self.root), "SECONDARY_EXISTING_DELIVERY_LOCK")
            delivery.assert_not_called()

    def test_stale_approval_not_published(self):
        self.evidence["approved_at"] = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
        self.write_receipt()
        with patch("src.buffer_second_channel.deliver") as delivery:
            self.assertEqual(run_secondary(self.root), "SECONDARY_STALE_APPROVAL")
            delivery.assert_not_called()

    def test_claim_before_mutation_and_durable_second_receipt(self):
        events = []
        from src import buffer_delivery
        def set_destination(*args, **kwargs):
            buffer_delivery.CHANNEL = "6aeccdabe29c69a17173a06c"
        def commit(root, marker, record, claim=False):
            events.append(record["status"])
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text(json.dumps(record))
        def send(*args, **kwargs):
            events.append("API")
            self.assertEqual(json.loads(Path(args[1]).read_text())["channel_id"],
                             "6aeccdabe29c69a17173a06c")
            return {"status": "SCHEDULED", "post_id": "secondary-post", "asset_id": "asset",
                    "due_at": "2026-12-11T14:00:00Z"}
        with patch("src.buffer_second_channel.configure_destination", side_effect=set_destination), \
             patch("src.buffer_second_channel.reconcile_cooldown", return_value=False), \
             patch("src.buffer_second_channel._commit", side_effect=commit), \
             patch("src.buffer_second_channel.deliver", side_effect=send):
            self.assertEqual(run_secondary(self.root), "SECONDARY_SCHEDULED")
        self.assertEqual(events, ["CLAIMED", "API", "SCHEDULED"])
        self.assertEqual(read_claims(self.root), ["primary-post"])
        self.assertEqual(read_claims(self.root, channel_handle=SECONDARY), ["secondary-post"])

    def test_budgets_are_independent_and_fail_closed(self):
        budget = self.root / "state/buffer-secondary-publication-budget.json"
        budget.parent.mkdir()
        budget.write_text(json.dumps({"version": 1, "claims": [{
            "sha256": self.hash, "at": datetime.now(timezone.utc).isoformat()}]}))
        self.assertEqual(len(_secondary_claims(self.root, datetime.now(timezone.utc))), 1)
        budget.write_text("not json")
        self.assertEqual(run_secondary(self.root), "SECONDARY_STATE_UNVERIFIED")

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
