import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from urllib.parse import quote

from src.swiss_discovery import candidate, add_private, rotate_links, collect_seed, seed_links
from src.merchant_product_data import extract
from src.merchant_evidence_builder import collect

URL = "https://shop.example/products/kettle"
PROMO = {"url": "https://shop.example/gifts", "promotionId": 1, "regions": {"list":[{"countryCode":"CH"}]},
         "advertiser": {"id": 42, "joined": True}}


def page(price="19.90", **extra):
    offer = dict(price=price, priceCurrency="CHF", availability="InStock",
                 shippingDetails={"shippingDestination":{"addressCountry":"CH"}})
    offer.update(extra)
    product = {"@type":"Product","name":"Wasserkocher", "url":URL, "offers":{"@type":"Offer", **offer}}
    return '<script type="application/ld+json">'+json.dumps({"@type":"ProductGroup","hasVariant":[product]})+'</script>'


def tracking(url):
    return json.dumps({"url":"https://www.awin1.com/cread.php?awinmid=42&awinaffid=3142204&ued="+quote(url,safe="")})


class Discovery(unittest.TestCase):
    def test_private_roundtrip(self):
        row = candidate(PROMO, URL, extract(page(),URL))
        with tempfile.TemporaryDirectory() as root:
            feed = Path(root)/"feed.csv"
            self.assertEqual(add_private(feed,[row],"test",lambda *a,**kw:tracking(URL+"x")),0)
            api = lambda *a,**kw:tracking(URL)
            self.assertEqual(add_private(feed,[row,row],"test",api),1)
            self.assertEqual(add_private(feed,[row],"test",api),0)
            def read(price):
                return lambda url,*args: "User-agent: *\nAllow: /" if url.endswith(".txt") else page(price)
            self.assertEqual(collect(feed,reader=read("19.90"))[0]["eligible"],1)
            self.assertEqual(collect(feed,reader=read("20.00"))[0]["eligible"],0)

    def test_wrong_variant_and_exclusions(self):
        for kwargs in [dict(url=URL+"?size=1"),dict(availability="OutOfStock"),
                       dict(priceCurrency="EUR"),dict(shippingDetails={"doesNotShip":True,
                           "shippingDestination":{"addressCountry":"CH"}})]:
            self.assertIsNone(candidate(PROMO,URL,extract(page(**kwargs),URL)))
        for change in [dict(advertiser={"joined":False,"id":42}),dict(regions={}),dict(url="https://other.example")]:
            self.assertIsNone(candidate(dict(PROMO,**change),URL,extract(page(),URL)))

    def test_rotation(self):
        urls=[URL+str(i) for i in range(8)]
        state={hashlib.sha256(u.encode()).hexdigest():99000 for u in urls[:5]}
        self.assertEqual(rotate_links(urls,state,100000),urls[5:])

    def test_sample_is_private_and_host_bound(self):
        pool={}
        for i in range(90):
            collect_seed(pool,dict(merchant_id="42",merchant_deep_link=URL+str(i),in_stock="1"),"13")
        self.assertEqual(len(pool["42"]),30)
        self.assertEqual(seed_links({"42":[URL,"https://other.example/p"],"43":[URL+"2"]},PROMO),{URL})
