import csv
import gzip
import tempfile
import unittest
from pathlib import Path
from src.awin_feed_audit import audit

class FeedAuditTests(unittest.TestCase):
    def test_nonfinite_prices_are_invalid(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "feed.csv.gz"
            fields = ["merchant_id", "merchant_product_id", "product_name", "search_price", "aw_deep_link"]
            with gzip.open(path, "wt", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=fields)
                writer.writeheader()
                for i, price in enumerate(["nan", "inf", "-inf", "0", "-1", "12.50"]):
                    writer.writerow(dict(merchant_id="1", merchant_product_id=str(i), product_name="Fixture", search_price=price, aw_deep_link="https://www.awin1.com/fixture"))
            result = audit(path)
            self.assertEqual(result["total_rows"], 6)
            self.assertEqual(result["invalid_rows"], 5)
            self.assertEqual(result["publishable_deals"], 0)
            self.assertFalse(result["publishing_enabled"])
