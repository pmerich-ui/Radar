import csv
import hashlib
import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch

from src.verified_product_media import run

NOW = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc)


class VerifiedMediaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.feed = self.root / "feed.csv"
        self.proofs = self.root / "proof.json"
        self.checkout = self.root / "media"
        self.checkout.mkdir()
        self.output = self.root / "output"
        self.row = {
            "merchant_id": "123", "aw_product_id": "456", "currency": "CHF",
            "in_stock": "true", "search_price": "19.90",
            "aw_deep_link": "https://www.awin1.com/pclick.php?p=456&a=3142204&m=123",
            "merchant_deep_link": "https://shop.example/product/456",
            "merchant_image_url": "https://shop.example/pic.jpg",
            "product_name": "Fixture item", "merchant_name": "Fixture shop",
            "last_updated": (NOW - timedelta(minutes=10)).isoformat(),
        }
        self.proof = {
            "merchant_id": "123", "aw_product_id": "456",
            "price": "19.90", "product_url": self.row["merchant_deep_link"],
            "affiliate_url": self.row["aw_deep_link"], "image_url": self.row["merchant_image_url"],
            "checked_at": (NOW - timedelta(minutes=10)).isoformat(),
            "price_evidence": "fixture merchant price",
            "delivery_evidence": "fixture delivery",
            "affiliate_evidence": "fixture awin provider",
            "rights_evidence": "original_typography_no_third_party_assets",
            "visual_mode": "original_typography", "swiss_delivery": True,
        }
        self.write()

    def write(self):
        with self.feed.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(self.row))
            writer.writeheader()
            writer.writerow(self.row)
        self.proofs.write_text(json.dumps({"123:456": self.proof}))

    def fake_produce(self, manifest, output):
        image = Path(output) / "ad.png"
        image.write_bytes(b"valid only for stub")
        return {"image": "ad.png", "image_sha256": hashlib.sha256(image.read_bytes()).hexdigest()}

    def test_stages_only_proven_image_with_affiliate_flags(self):
        receipts = []
        def capture(image, receipt, checkout):
            receipts.append(json.loads(Path(receipt).read_text()))
            return "STAGED"
        with patch("src.verified_product_media.produce", side_effect=self.fake_produce):
            result = run(self.feed, self.proofs, self.output, self.checkout, now=NOW, stage_media=capture)
        self.assertEqual(result["images_staged"], 1)
        self.assertEqual(result["images_rendered"], 1)
        self.assertTrue(receipts[0]["affiliate_verified"])
        self.assertIn("Werbung", receipts[0]["caption"])
        self.assertNotIn("price_evidence", receipts[0])

    def test_existing_lock_prevents_duplicate_stage(self):
        digest = hashlib.sha256(b"valid only for stub").hexdigest()
        lock = self.checkout / "delivery-locks" / (digest + ".json")
        lock.parent.mkdir()
        lock.write_text(json.dumps({"status": "SCHEDULED"}))
        def never(*args):
            raise AssertionError("already delivered media must not be staged")
        with patch("src.verified_product_media.produce", side_effect=self.fake_produce):
            result = run(self.feed, self.proofs, self.output, self.checkout, now=NOW, stage_media=never)
        self.assertEqual(result["status"], "ALL_IMAGES_ALREADY_CLAIMED")

    def test_no_proof_no_render(self):
        self.proofs.write_text("{}")
        with patch("src.verified_product_media.produce") as produce:
            result = run(self.feed, self.proofs, self.output, self.checkout, now=NOW)
        produce.assert_not_called()
        self.assertEqual(result["status"], "NO_VERIFIED_MEDIA")
