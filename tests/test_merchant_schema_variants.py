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

    def test_offer_url_identifies_exact_product_when_product_url_missing(self):
        p = product()
        p.pop("mainEntityOfPage")
        p["offers"]["url"] = URL
        items = extract(markup(p), URL)
        self.assertEqual(len(items), 1)
        self.assertTrue(items[0]["swiss_delivery_hint"])

    def test_unrelated_offer_url_does_not_infer_product_identity(self):
        p = product()
        p.pop("mainEntityOfPage")
        p["offers"]["url"] = "https://shop.example/product/other"
        self.assertEqual(extract(markup(p), URL), [])

    def test_conflicting_product_url_rejects_matching_offer_url(self):
        p = product()
        p["url"] = "https://shop.example/product/other"
        p["offers"]["url"] = URL
        self.assertEqual(extract(markup(p), URL), [])

    def test_same_page_graph_offer_and_shipping_reference(self):
        p = {"@type": "Product", "url": URL, "name": "Testware",
             "offers": {"@id": "#deal"}}
        offer = {"@type": "Offer", "@id": "#deal", "priceCurrency": "CHF",
                 "price": "34.90", "availability": "https://schema.org/InStock",
                 "shippingDetails": {"@id": "#shipping"}}
        shipping = {"@id": "#shipping", "@type": "OfferShippingDetails",
                    "shippingDestination": {"@type": "DefinedRegion", "addressCountry": "CH"}}
        items = extract(markup({"@graph": [p, offer, shipping]}), URL)
        self.assertEqual(len(items), 1)
        self.assertTrue(items[0]["swiss_delivery_hint"])

    def test_remote_or_unrelated_graph_offer_never_confirms_price(self):
        p = {"@type": "Product", "url": URL, "name": "Testware",
             "offers": {"@id": "https://other.example/product#deal"}}
        offer = {"@type": "Offer", "@id": "https://other.example/product#deal",
                 "price": "34.90", "priceCurrency": "CHF",
                 "availability": "https://schema.org/InStock",
                 "shippingDetails": {"shippingDestination": {"addressCountry": "CH"}}}
        self.assertEqual(extract(markup({"@graph": [p, offer]}), URL), [])

    def test_no_swiss_shipping_still_not_sufficient_with_offer_url(self):
        p = product()
        p.pop("mainEntityOfPage")
        p["offers"]["url"] = URL
        p["offers"]["shippingDetails"]["shippingDestination"]["addressCountry"] = "DE"
        items = extract(markup(p), URL)
        self.assertEqual(len(items), 1)
        self.assertFalse(items[0]["swiss_delivery_hint"])

    def test_tracking_only_query_is_not_a_distinct_product(self):
        p = product()
        p["mainEntityOfPage"] = {"@id": URL}
        self.assertEqual(len(extract(markup(p), URL + "?utm_source=awin&gclid=abc")), 1)

    def test_variant_query_never_disappears_as_tracking(self):
        p = product()
        self.assertEqual(extract(markup(p), URL + "?variant=2&utm_source=awin"), [])
        p["mainEntityOfPage"] = {"@id": URL + "?variant=1"}
        self.assertEqual(extract(markup(p), URL + "?variant=2"), [])

    def test_unrecognised_query_remains_part_of_exact_identity(self):
        p = product()
        self.assertEqual(extract(markup(p), URL + "?ref=other"), [])

    def test_private_schema_diagnostic_stages(self):
        from src.merchant_product_data import diagnose
        self.assertEqual(diagnose(markup({"@type": "WebPage", "@id": URL}), URL),
                         "NO_PRODUCT_NODE")
        p = product()
        p["mainEntityOfPage"] = {"@id": URL + "?variant=wrong"}
        self.assertEqual(diagnose(markup(p), URL),
                         "PRODUCT_IDENTITY_UNMATCHED")
        p = product()
        p["offers"]["availability"] = "https://schema.org/OutOfStock"
        self.assertEqual(diagnose(markup(p), URL), "NO_IN_STOCK_OFFER")
        p = product()
        p["offers"]["priceSpecification"]["priceCurrency"] = "EUR"
        self.assertEqual(diagnose(markup(p), URL), "NO_VALID_CHF_OFFER_PRICE")
        self.assertEqual(diagnose(markup(product()), URL), "OFFER_STRUCTURE_MATCHED")

    def test_out_of_stock_rejected(self):
        p = product()
        p["offers"]["availability"] = "https://schema.org/OutOfStock"
        self.assertFalse(extract(markup(p), URL))


if __name__ == "__main__":
    unittest.main()

class NestedProductTest(unittest.TestCase):
    def test_only_page_main_entity(self):
        page = {"@type":"WebPage", "mainEntity":product()}
        self.assertEqual(len(extract(markup(page),URL)), 1)
        self.assertFalse(extract(markup({"@type":"WebPage","relatedLink":product()}),URL))
