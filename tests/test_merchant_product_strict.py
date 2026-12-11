"""Schema.org extraction variants and rejection of insufficient product proof."""
import json
import unittest

from src.merchant_product_data import extract, same_product

URL = "https://merchant.example/product/123"


def html(product):
    return '<script type="application/ld+json">' + json.dumps(product) + '</script>'


def product():
    return {
        "@context": "https://schema.org",
        "@type": "https://schema.org/Product",
        "url": URL, "name": "Produkt",
        "offers": {
            "@type": "https://schema.org/Offer",
            "priceCurrency": "CHF", "price": "24.90",
            "availability": "https://schema.org/InStock",
            "shippingDetails": [
                {"shippingDestination": [{"addressCountry": "DE"}, {"addressCountry": "CH"}]}
            ],
        },
    }


class MerchantProductStrictTests(unittest.TestCase):
    def test_current_chf_offer_with_explicit_swiss_shipping(self):
        results = extract(html(product()), URL)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["price"], "24.90")
        self.assertTrue(results[0]["swiss_delivery_hint"])
        self.assertFalse(results[0]["rights_verified"])

    def test_missing_shipping_never_qualifies_as_swiss(self):
        p = product()
        p["offers"].pop("shippingDetails")
        rows = extract(html(p), URL)
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]["swiss_delivery_hint"])

    def test_missing_explicit_inventory_rejected(self):
        p = product()
        p["offers"].pop("availability")
        self.assertEqual(extract(html(p), URL), [])

    def test_mismatched_product_url_rejected(self):
        p = product()
        p["url"] = "https://merchant.example/product/other"
        self.assertEqual(extract(html(p), URL), [])

    def test_wrong_currency_rejected(self):
        p = product()
        p["offers"]["priceCurrency"] = "EUR"
        self.assertEqual(extract(html(p), URL), [])

    def test_ambiguous_product_query_rejected(self):
        self.assertFalse(same_product(URL + "?variant=other", URL))

    def test_graph_payload_handled(self):
        p = product()
        self.assertEqual(len(extract(html({"@graph": [p]}), URL)), 1)

    def test_invalid_number_rejected(self):
        p = product()
        p["offers"]["price"] = "NaN"
        self.assertFalse(extract(html(p), URL))


if __name__ == "__main__":
    unittest.main()
