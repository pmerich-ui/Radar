"""Alternative but explicit merchant product JSON-LD must remain fail-closed."""
import json
import unittest

from src.merchant_product_data import extract

URL = "https://shop.example/product/123"


def markup(item):
    return '<script type="application/ld+json">' + json.dumps(item) + '</script>'


def offer():
    return {
        "@type": "https://schema.org/Offer",
        "availability": "https://schema.org/InStock",
        "shippingDetails": {
            "shippingDestination": {"@type": "DefinedRegion", "addressCountry": "CH"}
        },
        "priceSpecification": {
            "@type": "UnitPriceSpecification",
            "priceCurrency": "CHF",
            "price": "34.90",
        },
    }


def product():
    return {
        "@type": "Product",
        "name": "Testware",
        "mainEntityOfPage": {"@id": URL},
        "offers": offer(),
    }


class SchemaVariantTests(unittest.TestCase):
    def test_main_entity_and_unit_price_are_independent_live_proof(self):
        items = extract(markup(product()), URL)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["price"], "34.90")
        self.assertTrue(items[0]["swiss_delivery_hint"])
        self.assertFalse(items[0]["rights_verified"])
        self.assertFalse(items[0]["affiliate_verified"])

    def test_matching_graph_product_id(self):
        p = product()
        p.pop("mainEntityOfPage")
        p["@id"] = URL + "#product"
        self.assertEqual(len(extract(markup({"@graph": [p]}), URL)), 1)

    def test_mismatched_explicit_product_url_never_falls_back(self):
        p = product()
        p["url"] = "https://shop.example/product/unrelated"
        self.assertFalse(extract(markup(p), URL))

    def test_no_product_identifier_never_assumes_product_page(self):
        p = product()
        p.pop("mainEntityOfPage")
        self.assertFalse(extract(markup(p), URL))

    def test_missing_currency_never_assumes_chf(self):
        p = product()
        p["offers"]["priceSpecification"].pop("priceCurrency")
        self.assertFalse(extract(markup(p), URL))

    def test_conflicting_multiple_specifications_rejected(self):
        p = product()
        spec = p["offers"]["priceSpecification"]
        p["offers"]["priceSpecification"] = [spec, dict(spec, price="49.90")]
        self.assertFalse(extract(markup(p), URL))

    def test_direct_offer_wrong_currency_never_uses_nested_price(self):
        p = product()
        p["offers"]["price"] = "34.90"
        p["offers"]["priceCurrency"] = "EUR"
        self.assertFalse(extract(markup(p), URL))

    def test_shipping_to_other_country_does_not_verify_ch(self):
        p = product()
        p["offers"]["shippingDetails"]["shippingDestination"]["addressCountry"] = "DE"
        items = extract(markup(p), URL)
        self.assertEqual(len(items), 1)
        self.assertFalse(items[0]["swiss_delivery_hint"])

    def test_out_of_stock_rejected(self):
        p = product()
        p["offers"]["availability"] = "https://schema.org/OutOfStock"
        self.assertFalse(extract(markup(p), URL))


if __name__ == "__main__":
    unittest.main()
