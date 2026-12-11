import csv
import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path

from src.verified_offer_catalog import run, select_verified

NOW = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc)


class CatalogTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.feed = self.root / "feed.csv"
        self.evidence = self.root / "evidence.json"
        self.docs = self.root / "docs-offers.json"
        self.site = self.root / "site-deals.json"
        self.row = dict(
            merchant_id="123", aw_product_id="456",
            currency="CHF", in_stock="true", search_price="19.90",
            aw_deep_link="https://www.awin1.com/pclick.php?p=456&a=3142204&m=123",
            merchant_deep_link="https://shop.example/product/456",
            merchant_image_url="https://shop.example/pic.jpg",
            product_name="Example item", merchant_name="Shop",
            last_updated=(NOW - timedelta(minutes=20)).isoformat()
        )
        self.proof = dict(
            merchant_id="123", aw_product_id="456",
            price="19.90", product_url=self.row["merchant_deep_link"],
            affiliate_url=self.row["aw_deep_link"], image_url=self.row["merchant_image_url"],
            checked_at=(NOW - timedelta(minutes=10)).isoformat(),
            price_evidence="fixture independent checkout",
            delivery_evidence="fixture Swiss delivery",
            rights_evidence="original_typography_no_third_party_assets",
            affiliate_evidence="fixture provider attribution",
            swiss_delivery=True, visual_mode="original_typography"
        )
        self.write()

    def write(self):
        with self.feed.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(self.row))
            w.writeheader()
            w.writerow(self.row)
        self.evidence.write_text(json.dumps({"123:456": self.proof}))

    def test_verified_offer_publishes_without_private_evidence(self):
        r = run(self.feed, self.evidence, self.docs, self.site, now=NOW)
        self.assertEqual(r["status"], "VERIFIED_CATALOG_READY")
        docs = json.loads(self.docs.read_text())
        site = json.loads(self.site.read_text())
        self.assertEqual(docs[0]["affiliate_url"], self.row["aw_deep_link"])
        self.assertEqual(docs[0]["image_url"], "")
        self.assertEqual(site["offers"][0]["status"], "verified")
        self.assertNotIn("price_evidence", self.docs.read_text())
        self.assertNotIn("delivery_evidence", self.site.read_text())

    def test_no_evidence_never_overwrites_site(self):
        self.evidence.write_text("{}")
        self.docs.write_text("existing")
        self.site.write_text("existing")
        self.assertEqual(run(self.feed, self.evidence, self.docs, self.site, now=NOW)["status"], "NO_VERIFIED_PRODUCTS")
        self.assertEqual(self.docs.read_text(), "existing")
        self.assertEqual(self.site.read_text(), "existing")

    def test_price_mismatch_blocks(self):
        self.proof["price"] = "18.90"
        self.write()
        self.assertEqual(select_verified(self.feed, self.evidence, now=NOW), ([], []))

    def test_changed_link_blocks(self):
        self.proof["affiliate_url"] = "https://www.awin1.com/pclick.php?p=999&a=3142204"
        self.write()
        self.assertEqual(select_verified(self.feed, self.evidence, now=NOW), ([], []))

    def test_current_import_time_proves_fresh_feed_when_merchant_time_missing(self):
        self.row["last_updated"] = ""
        self.row["feed_retrieved_at"] = (NOW - timedelta(minutes=5)).isoformat()
        self.write()
        docs, site = select_verified(self.feed, self.evidence, now=NOW)
        self.assertEqual(len(docs), 1)
        self.assertEqual(len(site), 1)

    def test_expired_feed_blocks(self):
        self.row["last_updated"] = (NOW - timedelta(hours=8)).isoformat()
        self.write()
        self.assertEqual(select_verified(self.feed, self.evidence, now=NOW), ([], []))

    def test_unconfirmed_delivery_blocks(self):
        self.proof["swiss_delivery"] = False
        self.write()
        self.assertEqual(select_verified(self.feed, self.evidence, now=NOW), ([], []))

    def test_missing_rights_blocks(self):
        self.proof["rights_evidence"] = ""
        self.write()
        self.assertEqual(select_verified(self.feed, self.evidence, now=NOW), ([], []))

    def test_wrong_product_id_blocks(self):
        self.proof["aw_product_id"] = "other"
        self.write()
        self.assertEqual(select_verified(self.feed, self.evidence, now=NOW), ([], []))

    def test_duplicate_offer_deduplicated(self):
        with self.feed.open("a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=list(self.row)).writerow(self.row)
        docs, site = select_verified(self.feed, self.evidence, now=NOW)
        self.assertEqual(len(docs), 1)
        self.assertEqual(len(site), 1)

    def test_untrusted_image_not_published_without_asset_rights(self):
        self.proof["visual_mode"] = "photo"
        self.proof["rights_evidence"] = "only seller photo, not licensed"
        self.write()
        self.assertEqual(select_verified(self.feed, self.evidence, now=NOW), ([], []))


if __name__ == "__main__":
    unittest.main()
