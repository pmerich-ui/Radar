import csv
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from src.merchant_evidence_builder import collect

NOW = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc)
PRODUCT = "https://shop.example/product/456"


class EvidenceBuilderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.feed = Path(self.temp.name) / "feed.csv"
        self.row = {
            "currency": "CHF", "in_stock": "true", "search_price": "19.90",
            "merchant_id": "123", "aw_product_id": "456", "product_name": "Fixture",
            "merchant_name": "Shop", "merchant_deep_link": PRODUCT,
            "aw_deep_link": "https://www.awin1.com/pclick.php?p=456&a=3142204&m=123",
            "merchant_image_url": "https://shop.example/image.png",
            "last_updated": "2026-12-11T09:50:00+00:00",
        }
        self.write()
        self.document = {
            "@context": "https://schema.org", "@type": "Product",
            "url": PRODUCT, "name": "Fixture",
            "offers": {"@type": "Offer", "priceCurrency": "CHF",
                       "price": "19.90", "availability": "https://schema.org/InStock",
                       "shippingDetails": {"shippingDestination": {"addressCountry": "CH"}}}
        }

    def write(self):
        with self.feed.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(self.row))
            writer.writeheader()
            writer.writerow(self.row)

    def reader(self, url, hosts, allowed_path=None):
        if url.endswith("/robots.txt"):
            return "User-agent: *\nAllow: /"
        return '<script type="application/ld+json">' + json.dumps(self.document) + "</script>"

    def test_valid_exact_live_offer(self):
        with patch("src.merchant_evidence_builder.time.sleep"):
            counts, proofs = collect(self.feed, now=NOW, reader=self.reader)
        self.assertEqual(counts["eligible"], 1)
        self.assertEqual(len(proofs), 1)
        self.assertEqual(proofs["123:456"]["visual_mode"], "original_typography")

    def test_bounded_checks_prioritize_joined_authenticated_photo_without_skipping_facts(self):
        self.row["dealradar_image_source"] = "authenticated_awin_datafeed"
        other = dict(self.row, aw_product_id="457", merchant_image_url="",
                     dealradar_image_source="")
        with self.feed.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(self.row))
            writer.writeheader()
            writer.writerow(other)
            writer.writerow(self.row)
        with patch("src.merchant_evidence_builder.time.sleep"), \
             patch("src.awin_image_rights.bind_photo", return_value={
                 "photo": "fixture.img", "photo_sha256": "a" * 64,
                 "visual_mode": "awin_feed_photo"}) as bind:
            counts, proofs = collect(self.feed, now=NOW, reader=self.reader,
                                     limit=1, photo_root=Path(self.temp.name),
                                     members={"123"})
        self.assertEqual(counts["checked"], 1)
        self.assertIn("123:456", proofs)
        self.assertEqual(proofs["123:456"]["visual_mode"], "awin_feed_photo")
        self.assertEqual(bind.call_count, 1)

    def test_duplicate_feed_rows_do_not_consume_check_budget(self):
        with self.feed.open("a", encoding="utf-8", newline="") as f:
            csv.DictWriter(f, fieldnames=list(self.row)).writerow(self.row)
        with patch("src.merchant_evidence_builder.time.sleep"):
            counts, proofs = collect(self.feed, now=NOW, reader=self.reader)
        self.assertEqual(counts["checked"], 1)
        self.assertEqual(counts["eligible"], 1)
        self.assertEqual(counts["merchant_evidence_diagnostics"]["duplicate_feed_rows_skipped"], 1)

    def test_quota_exhaustion_stops_fallback_but_not_direct_checks(self):
        other = dict(self.row, aw_product_id="457")
        with self.feed.open("a", encoding="utf-8", newline="") as f:
            csv.DictWriter(f, fieldnames=list(self.row)).writerow(other)
        class Exhausted:
            def enabled(self): return True
            def __call__(self, *args):
                raise ValueError("FIRECRAWL_DAILY_QUOTA_EXHAUSTED")
        def direct(url, hosts, allowed_path=None):
            return "User-agent: *\nAllow: /" if url.endswith("/robots.txt") else "<html></html>"
        with patch("src.merchant_evidence_builder.time.sleep"):
            counts, proofs = collect(self.feed, now=NOW, reader=direct, fallback=Exhausted())
        self.assertEqual(counts["checked"], 2)
        self.assertEqual(counts["firecrawl_attempts"], 1)
        self.assertFalse(proofs)

    def test_equivalent_schema_variants(self):
        self.document["@type"] = "https://schema.org/Product"
        self.document["url"] = "/product/456/"
        offer = self.document["offers"]
        offer["@type"] = ["https://schema.org/Offer"]
        offer["availability"] = "InStock"
        offer["shippingDetails"]["shippingDestination"]["addressCountry"] = {"identifier": "CH"}
        with patch("src.merchant_evidence_builder.time.sleep"):
            counts, proofs = collect(self.feed, now=NOW, reader=self.reader)
        self.assertEqual(counts["eligible"], 1)

    def test_other_product_query_not_accepted(self):
        self.document["url"] = PRODUCT + "?variant=other"
        with patch("src.merchant_evidence_builder.time.sleep"):
            counts, proofs = collect(self.feed, now=NOW, reader=self.reader)
        self.assertFalse(proofs)
        self.assertEqual(counts["blocked_reasons"]["NO_STRUCTURED_CHF_IN_STOCK_OFFER"], 1)

    def test_verified_download_timestamp_supersedes_missing_merchant_date(self):
        self.row["last_updated"] = ""
        self.row["feed_retrieved_at"] = "2026-12-11T09:55:00+00:00"
        self.write()
        with patch("src.merchant_evidence_builder.time.sleep"):
            counts, proofs = collect(self.feed, now=NOW, reader=self.reader)
        self.assertEqual(counts["eligible"], 1)
        self.assertEqual(len(proofs), 1)

    def test_missing_all_freshness_stamps_rejected(self):
        self.row["last_updated"] = ""
        self.write()
        with patch("src.merchant_evidence_builder.time.sleep"):
            counts, proofs = collect(self.feed, now=NOW, reader=self.reader)
        self.assertFalse(proofs)
        self.assertEqual(counts["blocked_reasons"]["INVALID_FEED_TIMESTAMP"], 1)

    def test_rendered_page_fallback_can_supply_missing_jsonld(self):
        class Rendered:
            def enabled(self):
                return True
            def __call__(self, url, hosts, allowed):
                assert allowed(url)
                return self_page
        self_page = '<script type="application/ld+json">' + json.dumps(self.document) + '</script>'
        def direct(url, hosts, allowed_path=None):
            if url.endswith("/robots.txt"):
                return "User-agent: *\nAllow: /"
            return "<html>no structured product data in static response</html>"
        with patch("src.merchant_evidence_builder.time.sleep"):
            counts, proofs = collect(self.feed, now=NOW, reader=direct, fallback=Rendered())
        self.assertEqual(counts["eligible"], 1)
        self.assertEqual(counts["firecrawl_approved"], 1)
        self.assertEqual(len(proofs), 1)

    def test_rendered_html_does_not_override_bad_price(self):
        class Rendered:
            def enabled(self):
                return True
            def __call__(self, url, hosts, allowed):
                return '<script type="application/ld+json">' + json.dumps(self_page) + '</script>'
        self_page = json.loads(json.dumps(self.document))
        self_page["offers"]["price"] = "20.90"
        def direct(url, hosts, allowed_path=None):
            if url.endswith("/robots.txt"):
                return "User-agent: *\nAllow: /"
            return "<html>no structured offer</html>"
        with patch("src.merchant_evidence_builder.time.sleep"):
            counts, proofs = collect(self.feed, now=NOW, reader=direct, fallback=Rendered())
        self.assertFalse(proofs)
        self.assertEqual(counts["blocked_reasons"]["LIVE_PRICE_MISMATCH"], 1)

    def test_wrong_merchant_price_blocks(self):
        self.document["offers"]["price"] = "21.90"
        with patch("src.merchant_evidence_builder.time.sleep"):
            counts, proofs = collect(self.feed, now=NOW, reader=self.reader)
        self.assertEqual(counts["eligible"], 0)
        self.assertFalse(proofs)

    def test_switzerland_delivery_required(self):
        self.document["offers"]["shippingDetails"]["shippingDestination"]["addressCountry"] = "DE"
        with patch("src.merchant_evidence_builder.time.sleep"):
            counts, proofs = collect(self.feed, now=NOW, reader=self.reader)
        self.assertFalse(proofs)

    def test_wrong_awin_publisher_blocks(self):
        self.row["aw_deep_link"] = "https://www.awin1.com/pclick.php?p=456&a=999&m=123"
        self.write()
        with patch("src.merchant_evidence_builder.time.sleep"):
            counts, proofs = collect(self.feed, now=NOW, reader=self.reader)
        self.assertFalse(proofs)

    def test_robots_disallow_blocks(self):
        def deny(url, hosts, allowed_path=None):
            return "User-agent: *\nDisallow: /" if url.endswith("/robots.txt") else self.reader(url, hosts, allowed_path)
        with patch("src.merchant_evidence_builder.time.sleep"):
            counts, proofs = collect(self.feed, now=NOW, reader=deny)
        self.assertFalse(proofs)


if __name__ == "__main__":
    unittest.main()
