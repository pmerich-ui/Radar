"""Official Awin enhanced feed candidate integration; no unchecked advertising."""
import csv
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from src.awin_enhanced_feed import run, _candidate, _tracked_url, _decode_feed
from src.merchant_evidence_builder import _affiliate_from_feed

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)
MERCHANT = "123"
PRODUCT_URL = "https://shop.example/product/456"
LINK = "https://www.awin1.com/cread.php?awinmid=123&awinaffid=3142204&ued=" + quote(PRODUCT_URL, safe="")


def product(price="24.90", availability="in_stock"):
    return {"meta": {"advertiser_id": 123},
            "product_basic": {"id": "456", "title": "Test product",
                              "link": PRODUCT_URL, "image_link": "https://shop.example/a.jpg"},
            "product_price": {"price": price, "currency": "CHF"},
            "product_availability": {"availability": availability}}


class EnhancedFeedTest(unittest.TestCase):
    def test_jsonl_feed_does_not_require_application_json_accept(self):
        from src.awin_enhanced_feed import _fetch
        class Response:
            status = 200
            def __enter__(self):
                return self
            def __exit__(self, *unused):
                return False
            def read(self, amount):
                return b'{"id":"item"}\\n'
        observed = []
        def opener(request, timeout):
            observed.append((request.full_url, request.get_header("Accept")))
            return Response()
        self.assertEqual(_fetch("/publishers/3142204/awinfeeds/download/123-retail-de_CH.jsonl",
                                "fixture-token", opener=opener), b'{"id":"item"}\\n')
        self.assertEqual(observed[0][1], "*/*")
        _fetch("/publishers/3142204/linkbuilder/generate", "fixture-token",
               payload={"advertiserId": 123}, opener=opener)
        self.assertEqual(observed[1][1], "application/json")


    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.merchants = self.root / "joined.json"
        self.merchants.write_text(json.dumps({"status": "COMPLETED", "merchants": [
            {"advertiser_id": MERCHANT, "name": "Swiss example", "region_hint": "CH"}
        ]}))
        self.feed = self.root / "feed.csv"
        self.columns = [
            "merchant_id", "aw_product_id", "currency", "in_stock", "search_price",
            "merchant_deep_link", "aw_deep_link", "product_name", "merchant_name",
            "merchant_image_url", "feed_retrieved_at",
        ]
        with self.feed.open("w", encoding="utf-8", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=self.columns)
            writer.writeheader()
            writer.writerow({"merchant_id": "999", "aw_product_id": "old", "currency": "CHF",
                             "in_stock": "true", "search_price": "15.00",
                             "merchant_deep_link": "https://older.example/product/1",
                             "aw_deep_link": "https://www.awin1.com/pclick.php?p=1&a=3142204&m=999",
                             "product_name": "Older offer", "merchant_name": "Older",
                             "merchant_image_url": "", "feed_retrieved_at": NOW.isoformat()})

    def rows(self):
        with self.feed.open(encoding="utf-8", newline="") as file:
            return list(csv.DictReader(file))

    def reader(self, feed_products=None, generated=LINK):
        feed_products = [product()] if feed_products is None else feed_products
        calls = []
        def read(path, token, *, payload=None):
            self.assertEqual(token, "fixture-token")
            calls.append((path, payload))
            if "/awinfeeds/download/" in path:
                return ("\n".join(json.dumps(p) for p in feed_products)+"\n").encode()
            self.assertEqual(path, "/publishers/3142204/linkbuilder/generate")
            self.assertEqual(payload["advertiserId"], 123)
            self.assertEqual(payload["destinationUrl"], PRODUCT_URL)
            return json.dumps({"url": generated}).encode()
        return read, calls

    def test_exact_publisher_and_destination_added_privately(self):
        reader, calls = self.reader()
        result = run(self.merchants, self.feed, "fixture-token", now=NOW, reader=reader)
        self.assertEqual(result["status"], "AWIN_ENHANCED_CHECKED")
        self.assertEqual(result["products_added"], 1)
        self.assertEqual(len(self.rows()), 2)
        row = self.rows()[1]
        self.assertTrue(_affiliate_from_feed(row))
        self.assertEqual(row["search_price"], "24.90")
        self.assertEqual(row["merchant_deep_link"], PRODUCT_URL)
        self.assertEqual(len(calls), 2)

    def test_same_candidate_does_not_append_again(self):
        reader, _ = self.reader()
        run(self.merchants, self.feed, "fixture-token", now=NOW, reader=reader)
        result = run(self.merchants, self.feed, "fixture-token", now=NOW, reader=reader)
        self.assertEqual(result["products_added"], 0)
        self.assertEqual(len(self.rows()), 2)

    def test_incorrect_tracking_publisher_is_rejected(self):
        reader, _ = self.reader(generated=LINK.replace("awinaffid=3142204", "awinaffid=999"))
        result = run(self.merchants, self.feed, "fixture-token", now=NOW, reader=reader)
        self.assertEqual(result["products_added"], 0)
        self.assertEqual(len(self.rows()), 1)

    def test_ue_destination_is_exact_and_not_substitutable(self):
        self.assertTrue(_tracked_url(LINK, MERCHANT))
        self.assertFalse(_tracked_url(LINK.replace("awinmid=123", "awinmid=999"), MERCHANT))
        self.assertFalse(_tracked_url(LINK.replace("shop.example", "attacker.example"), "999"))

    def test_bad_live_price_and_stock_not_added(self):
        reader, calls = self.reader(feed_products=[product(price="0.00"), product(availability="out_of_stock")])
        result = run(self.merchants, self.feed, "fixture-token", now=NOW, reader=reader)
        self.assertEqual(result["products_added"], 0)
        self.assertEqual(len(calls), 1)

    def test_api_error_line_is_not_accepted(self):
        with self.assertRaisesRegex(ValueError, "AWIN_ENHANCED_INCOMPLETE_FEED"):
            _decode_feed(b'{"error": "truncated"}\n')

    def test_legacy_and_official_link_formats_both_checked(self):
        row = self.rows()[0]
        self.assertTrue(_affiliate_from_feed(row))
        row = {"merchant_id": MERCHANT, "merchant_deep_link": PRODUCT_URL, "aw_deep_link": LINK}
        self.assertTrue(_affiliate_from_feed(row))
        row["merchant_deep_link"] = "https://wrong.example/product/456"
        self.assertFalse(_affiliate_from_feed(row))
        row["merchant_deep_link"] = PRODUCT_URL
        row["aw_deep_link"] = LINK.replace("awinaffid=3142204", "awinaffid=123")
        self.assertFalse(_affiliate_from_feed(row))


if __name__ == "__main__":
    unittest.main()
