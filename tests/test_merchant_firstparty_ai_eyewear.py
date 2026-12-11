"""Explicit, current Swiss retailer first-party evidence must fail closed."""
import csv
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from src.merchant_firstparty_ai_eyewear import extract_firstparty, PURCHASE_PAGE
from src.merchant_evidence_builder import collect

HOME = "https://ai-eyewear.ch/"
HTML = """<html><h1>Even G2 kaufen, direkt beim autorisierten Partner</h1>
<section><h2>Form & Farbe</h2><p>Even G2 Smart Glasses</p>
<p>CHF 699.– inklusive Lade-Etui</p><span>An Lager · Versand 2–7 Werktage</span>
</section><h2>Warum beim Schweizer Partner</h2>
<p>Wir liefern in die Schweiz und nach Liechtenstein.</p></html>"""
NOW = datetime(2026, 12, 11, 15, 0, tzinfo=timezone.utc)


class FirstpartySwissPartnerTests(unittest.TestCase):
    def test_merchant_checkout_exact_current_price_stock_and_ch_shipping(self):
        offers = extract_firstparty(HTML, merchant_id="132251",
                                    title="Even Realities G2 Smart Glasses",
                                    target_url=HOME)
        self.assertEqual(len(offers), 1)
        self.assertEqual(offers[0]["price"], "699.00")
        self.assertTrue(offers[0]["in_stock"])
        self.assertTrue(offers[0]["swiss_delivery_hint"])

    def test_wrong_partner_or_product_never_approved(self):
        for merchant, title in [("999", "Even G2 Smart Glasses"),
                                ("132251", "Even Realities R1 Smart Ring"),
                                ("132251", "Even G2 Smart Glasses Brown2")]:
            self.assertEqual(extract_firstparty(HTML, merchant_id=merchant,
                             title=title, target_url=HOME), [])

    def test_wrong_or_ambiguous_url_never_approved(self):
        for url in ("https://other.example/", "https://ai-eyewear.ch/even-r1-smart-ring/",
                    "http://ai-eyewear.ch/", "https://ai-eyewear.ch/?variant=ring"):
            self.assertFalse(extract_firstparty(HTML, merchant_id="132251",
                             title="Even G2 Smart Glasses", target_url=url))

    def test_stock_price_and_shipping_not_inferred(self):
        title = "Even G2 Smart Glasses"
        for content in (HTML.replace("An Lager", "Ausverkauft"),
                        HTML.replace("CHF 699", "EUR 699"),
                        HTML.replace("CHF 699", "CHF 799"),
                        HTML.replace("Wir liefern in die Schweiz und nach Liechtenstein.",
                                     "Lieferung nur innerhalb Deutschlands.")):
            offers = extract_firstparty(content, merchant_id="132251",
                                        title=title, target_url=HOME)
            if "CHF 799" in content:
                self.assertEqual(len(offers), 1)  # must return actual live CHF price
                self.assertEqual(offers[0]["price"], "799.00")
            else:
                self.assertEqual(offers, [])

    def test_runner_produces_only_exact_current_awin_join(self):
        row = {
            "currency": "CHF", "in_stock": "true", "search_price": "699",
            "merchant_id": "132251", "aw_product_id": "47022129746",
            "product_name": "Even Realities G2 Smart Glasses",
            "merchant_name": "AI Eyewear Schweiz",
            "merchant_deep_link": HOME,
            "aw_deep_link": ("https://www.awin1.com/pclick.php?p=47022129746"
                             "&a=3142204&m=132251"),
            "merchant_image_url": "",
            "feed_retrieved_at": NOW.isoformat(),
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "feed.csv"
            with path.open("w", newline="") as output:
                writer = csv.DictWriter(output, fieldnames=row)
                writer.writeheader()
                writer.writerow(row)
            calls = []
            def reader(url, hosts, allow=None):
                calls.append(url)
                if url.endswith("/robots.txt"):
                    return "User-agent: *\\nAllow: /"
                if url == PURCHASE_PAGE:
                    return HTML
                return '<script type="application/ld+json">{"@type":"WebPage"}</script>'
            with patch("src.merchant_evidence_builder.time.sleep"):
                counts, proof = collect(path, now=NOW, reader=reader)
            self.assertEqual(counts["eligible"], 1)
            self.assertEqual(proof["132251:47022129746"]["price"], "699")
            self.assertIn(PURCHASE_PAGE, calls)
            row["search_price"] = "700"
            with path.open("w", newline="") as output:
                writer = csv.DictWriter(output, fieldnames=row)
                writer.writeheader()
                writer.writerow(row)
            with patch("src.merchant_evidence_builder.time.sleep"):
                counts, proof = collect(path, now=NOW, reader=reader)
            self.assertEqual(counts["eligible"], 0)
            self.assertFalse(proof)


if __name__ == "__main__":
    unittest.main()
