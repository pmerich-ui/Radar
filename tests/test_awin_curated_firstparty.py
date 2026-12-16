"""Authentic joined retailer direct offers: no fabricated links or unverified price."""
import csv
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from src.awin_curated_firstparty import run, PURCHASE_PAGE, INTERNAL_ID

NOW = datetime(2026, 12, 11, 15, 0, tzinfo=timezone.utc)
PAGE = """<h1>Even G2 Smart Glasses</h1>
<h2>Form & Farbe</h2><p>CHF 699.– inkl. Etui</p><p>An Lager</p>
<h2>Warum beim Schweizer Partner</h2><p>Wir liefern in die Schweiz und nach Liechtenstein.</p>"""
AWIN = ("https://www.awin1.com/cread.php?awinmid=132251&awinaffid=3142204"
        "&ued=https%3A%2F%2Fai-eyewear.ch%2Feven-g2-kaufen%2F")
HEADER = ["merchant_id","aw_product_id","currency","in_stock","search_price",
          "merchant_deep_link","aw_deep_link","product_name","merchant_name",
          "merchant_image_url","feed_retrieved_at"]


class CuratedFirstpartyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.feed = self.root / "feed.csv"
        with self.feed.open("w", newline="") as fh:
            csv.DictWriter(fh, fieldnames=HEADER).writeheader()
        self.merchants = self.root / "merchants.json"
        self.merchants.write_text(json.dumps(
            {"status":"COMPLETED","merchants":[
                {"advertiser_id":"132251","name":"AI Eyewear Schweiz"}]}))
        self.called = []

    def reader(self, url, hosts, allowed=None):
        self.called.append(url)
        if url.endswith("/robots.txt"):
            return "User-agent: *\nAllow: /"
        return PAGE

    def link(self, advertiser, dest, token, fetch):
        self.assertEqual((advertiser, dest, token),
                         ("132251", PURCHASE_PAGE, "test-token"))
        return AWIN

    def test_current_firstparty_merchant_and_awin_link_add_private_candidate(self):
        result = run(self.merchants, self.feed, "test-token", now=NOW,
                     reader=self.reader, link_api=self.link)
        self.assertEqual(result["status"], "CURATED_VERIFIED_FIRSTPARTY_CANDIDATE")
        self.assertEqual(result["added"], 1)
        with self.feed.open(newline="") as fh:
            row = list(csv.DictReader(fh))[0]
        self.assertEqual(row["aw_product_id"], INTERNAL_ID)
        self.assertEqual(row["search_price"], "699.00")
        self.assertEqual(row["aw_deep_link"], AWIN)
        self.assertEqual(row["merchant_deep_link"], PURCHASE_PAGE)
        again = run(self.merchants, self.feed, "test-token", now=NOW,
                    reader=self.reader, link_api=self.link)
        self.assertEqual(again["status"], "CURATED_EXISTING_AWIN_PRODUCT")

    def test_curated_offer_can_bootstrap_missing_primary_feed(self):
        self.feed.unlink()
        result = run(self.merchants, self.feed, "test-token", now=NOW,
                     reader=self.reader, link_api=self.link)
        self.assertEqual(result["added"], 1)
        self.assertEqual(self.feed.stat().st_mode & 0o777, 0o600)
        with self.feed.open(newline="") as fh:
            self.assertEqual(list(csv.DictReader(fh))[0]["aw_deep_link"], AWIN)

    def test_unjoined_partner_is_denied_before_network(self):
        self.merchants.write_text('{"status":"COMPLETED","merchants":[]}')
        result = run(self.merchants, self.feed, "test-token", now=NOW,
                     reader=self.reader, link_api=self.link)
        self.assertEqual(result["status"], "CURATED_MERCHANT_NOT_JOINED")
        self.assertFalse(self.called)

    def test_no_explicit_ch_shipping_or_in_stock_rejected(self):
        for page in (PAGE.replace("An Lager", "Ausverkauft"),
                     PAGE.replace("Wir liefern in die Schweiz und nach Liechtenstein.",
                                  "Wir liefern nur nach Deutschland.")):
            result = run(self.merchants, self.feed, "test-token", now=NOW,
                         reader=lambda url, hosts, allowed=None:
                             "User-agent: *\nAllow: /" if url.endswith("robots.txt") else page,
                         link_api=self.link)
            self.assertEqual(result["status"], "CURATED_FIRSTPARTY_PROOF_UNAVAILABLE")
            self.assertEqual(result["added"], 0)

    def test_failed_link_never_writes_product(self):
        result = run(self.merchants, self.feed, "test-token", now=NOW,
                     reader=self.reader, link_api=lambda *args: None)
        self.assertEqual(result["status"], "CURATED_AWIN_TRACKING_LINK_UNAVAILABLE")
        self.assertEqual(result["added"], 0)

    def test_robots_disallow_cannot_be_bypassed(self):
        result = run(self.merchants, self.feed, "test-token", now=NOW,
                     reader=lambda *args: "User-agent: *\nDisallow: /",
                     link_api=self.link)
        self.assertEqual(result["status"], "CURATED_ROBOTS_DISALLOWED")


if __name__ == "__main__":
    unittest.main()
