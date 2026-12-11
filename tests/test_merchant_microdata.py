"""Live merchant Product HTML microdata is an independent, strict evidence source."""
import unittest
from src.merchant_product_data import extract, diagnose

URL = "https://shop.example/produkt/123"
GOOD = """
<html><div itemscope itemtype="https://schema.org/Product">
<link itemprop="url" href="https://shop.example/produkt/123">
<span itemprop="name">Beispielprodukt</span>
<div itemprop="offers" itemscope itemtype="https://schema.org/Offer">
<meta itemprop="priceCurrency" content="CHF">
<meta itemprop="price" content="24.90">
<link itemprop="availability" href="https://schema.org/InStock">
<div itemprop="shippingDetails" itemscope itemtype="https://schema.org/OfferShippingDetails">
<div itemprop="shippingDestination" itemscope itemtype="https://schema.org/DefinedRegion">
<meta itemprop="addressCountry" content="CH">
</div></div></div></div></html>
"""

class MicrodataEvidenceTests(unittest.TestCase):
    def test_explicit_product_offer_swiss_shipping(self):
        items = extract(GOOD, URL)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["price"], "24.90")
        self.assertTrue(items[0]["swiss_delivery_hint"])
        self.assertEqual(diagnose(GOOD, URL), "OFFER_STRUCTURE_MATCHED")
        self.assertFalse(items[0]["rights_verified"])

    def test_wrong_currency_rejected(self):
        self.assertEqual(extract(GOOD.replace('content="CHF"', 'content="EUR"'), URL), [])

    def test_wrong_product_identity_rejected(self):
        self.assertEqual(extract(GOOD, URL + "?variant=blue"), [])

    def test_no_stock_rejected(self):
        self.assertEqual(extract(GOOD.replace("InStock", "OutOfStock"), URL), [])

    def test_no_ch_shipping_remains_unverified(self):
        items = extract(GOOD.replace('content="CH"', 'content="DE"'), URL)
        self.assertEqual(len(items), 1)
        self.assertFalse(items[0]["swiss_delivery_hint"])

    def test_untyped_unmarked_page_never_approved(self):
        self.assertEqual(extract('<span>CHF 24.90 in stock Switzerland</span>', URL), [])
        self.assertEqual(extract('<script type="application/json">{"price":24.9}</script>', URL), [])

    def test_unrelated_other_product_cannot_approve_target(self):
        self.assertEqual(extract(GOOD.replace('/produkt/123', '/produkt/other'), URL), [])

if __name__ == "__main__":
    unittest.main()
