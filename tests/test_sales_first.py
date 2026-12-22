import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.sales_first import sample, save_samples, source, guide_allowed, previously_staged, legacy_staged

URL = "https://shop.example/products/kettle"
NOW = datetime(2026, 12, 22, 12, tzinfo=timezone.utc)

def row(**kw):
    return dict(dict(merchant_id="42", aw_product_id="123", currency="EUR", in_stock="1",
                     search_price="9.99", merchant_deep_link=URL,
                     aw_deep_link="https://www.awin1.com/pclick.php?p=123&a=3142204&m=42",
                     merchant_image_url="https://shop.example/kettle.jpg",
                     product_name="Wasserkocher Blau", merchant_name="Shop"), **kw)

def page(title="Wasserkocher Blau", currency="CHF", availability="InStock", country="CH"):
    return '<script type="application/ld+json">' + json.dumps({
        "@type":"Product", "name":title, "url":URL, "offers":{"@type":"Offer",
        "price":"19.90", "priceCurrency":currency, "availability":availability,
        "shippingDetails":{"shippingDestination":{"addressCountry":country}}}}) + '</script>'

class SalesFirst(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root/"awin-merchants.json").write_text(json.dumps({"status":"COMPLETED","merchants":[{"advertiser_id":"42","status_hint":"active"}]}))

    def seed(self, value):
        pool = {}
        sample(pool,value,"2026122212")
        save_samples(self.root,pool,"2026122212")

    def reader(self, html):
        return lambda url, *a: "User-agent: *\nAllow: /" if url.endswith("robots.txt") else html

    def test_live_chf_not_fx_and_exact_original_image(self):
        self.seed(row())
        result = source(self.root,now=NOW,reader=self.reader(page()))
        self.assertEqual(result["added"],1)
        with (self.root/"awin-products.csv").open() as f:
            data = list(csv.DictReader(f))
        self.assertEqual(data[0]["currency"],"CHF")
        self.assertEqual(data[0]["search_price"],"19.90")
        self.assertEqual(data[0]["aw_deep_link"],row()["aw_deep_link"])
        self.assertEqual(data[0]["merchant_image_url"],row()["merchant_image_url"])
        self.assertEqual(data[0]["dealradar_image_source"],"authenticated_awin_datafeed")
        self.assertEqual(source(self.root,now=NOW,reader=self.reader(page()))["added"],0)
        from src.merchant_evidence_builder import collect
        self.assertEqual(collect(self.root/"awin-products.csv",now=NOW,reader=self.reader(page()))[0]["eligible"],1)
        self.assertEqual(collect(self.root/"awin-products.csv",now=NOW,reader=self.reader(page(title="Other",currency="EUR")))[0]["eligible"],0)

    def test_reject_wrong_variant_no_ch_delivery_or_wrong_currency(self):
        self.seed(row())
        for html in (page(title="Wasserkocher Rot"),page(currency="EUR"),page(country="DE"),page(availability="OutOfStock")):
            self.assertEqual(source(self.root,now=NOW,reader=self.reader(html))["added"],0)
        self.assertFalse((self.root/"awin-products.csv").exists())

    def test_reject_invalid_tracking(self):
        self.seed(row(aw_deep_link="https://www.awin1.com/pclick.php?p=999&a=3142204&m=42"))
        self.assertEqual(source(self.root,now=NOW,reader=self.reader(page()))["checked"],0)

    def test_sample_is_bounded(self):
        pool = {}
        for i in range(100):
            sample(pool,row(aw_product_id=str(i)),"hour")
        self.assertEqual(len(pool["42"]),12)
        save_samples(self.root,pool,"hour")
        self.assertEqual(len(json.loads((self.root/"awin-photo-candidates.json").read_text())),12)

    def test_guide_requires_four_distinct_schedules_not_renders(self):
        state = self.root/"state"
        state.mkdir()
        path = state/"hourly-health.json"
        self.assertFalse(guide_allowed(self.root))
        history = [{"delivery":"SCHEDULED","affiliate_offer_scheduled":"a"*24}]*5
        path.write_text(json.dumps({"history":history}))
        self.assertFalse(guide_allowed(self.root))
        history += [{"delivery":"SCHEDULED","affiliate_offer_scheduled":x*24} for x in "bcd"]
        path.write_text(json.dumps({"history":history}))
        self.assertTrue(guide_allowed(self.root))
        history.append({"delivery":"SCHEDULED","guide_scheduled":True})
        path.write_text(json.dumps({"history":history}))
        self.assertFalse(guide_allowed(self.root))

    def test_new_and_legacy_offer_locks_used_for_diversity(self):
        locks = self.root/"content-locks"
        locks.mkdir()
        (locks/"new.json").write_text(json.dumps({"offer_id":"b"*24}))
        self.assertEqual(previously_staged(self.root),{"b"*24})
        key = hashlib.sha256(b"image|42|123|9.99").hexdigest()
        (locks/(key+".json")).write_text("{}")
        self.assertTrue(legacy_staged(self.root,row()))
        self.assertFalse(legacy_staged(self.root,row(aw_product_id="456")))
