"""Awin clickref tracing with real publisher credentials but no fabricated sale."""
import unittest
from urllib.parse import parse_qs, urlsplit
from src.awin_clickref_attribution import reference, tagged_link, parse_reference, real_attribution

BASE = ("https://www.awin1.com/cread.php?awinmid=132251&awinaffid=3142204"
        "&ued=https%3A%2F%2Fai-eyewear.ch%2Feven-g2-kaufen%2F&platform=pl")
OFFER = "4fb77f63488af6719c948815"
CATALOG = [{"id": OFFER, "affiliate_url": BASE}]
P = reference(OFFER, "dy3ko4nveu0o")
S = reference(OFFER, "erco227")

def sale(tx, ref, advertiser="132251", status="approved", currency="CHF"):
    return {"id": tx, "advertiserId": advertiser, "clickRef": ref, "type": "Sale",
            "commissionStatus": status, "commissionAmount": {"currency": currency, "amount": "1.00"}}


class AwinClickrefTests(unittest.TestCase):
    def test_distinct_channel_links_keep_exact_merchant_and_publisher(self):
        primary = tagged_link(BASE, OFFER, "dy3ko4nveu0o")
        second = tagged_link(BASE, OFFER, "erco227")
        self.assertNotEqual(primary, second)
        q = parse_qs(urlsplit(primary).query)
        self.assertEqual(q["awinaffid"], ["3142204"])
        self.assertEqual(q["awinmid"], ["132251"])
        self.assertEqual(q["ued"], ["https://ai-eyewear.ch/even-g2-kaufen/"])
        self.assertEqual(q["clickref"], [P])
        self.assertEqual(parse_reference(S), {"channel": "erco227", "offer_id": OFFER})

    def test_unsafe_or_wrong_publisher_link_fails_closed(self):
        for link in (BASE.replace("3142204", "999"), BASE.replace("awin1.com", "awin1.com.evil.example"),
                     BASE+"&clickref=other", BASE.replace("cread.php", "pclick.php")):
            with self.assertRaises(ValueError):
                tagged_link(link, OFFER, "dy3ko4nveu0o")
        with self.assertRaises(ValueError):
            tagged_link(BASE, OFFER, "unknown")
        self.assertIsNone(parse_reference("abc"))

    def test_attribution_requires_actual_transaction_with_exact_clickref_and_merchant(self):
        rows = [sale("real-1", P), sale("real-2", S, status="pending"),
                sale("wrong-advertiser", P, advertiser="999"),
                sale("wrong-currency", P, currency="EUR"),
                sale("unknown", "unknown"), sale("wrong-product", "dr_p_" + "f"*24)]
        result = real_attribution(rows, CATALOG)
        self.assertEqual(result["attributed_chf_transactions"], 2)
        self.assertEqual(result["attributed_approved_chf_transactions"], 1)
        self.assertEqual(result["channel_attributed_transactions"]["dy3ko4nveu0o"], 1)
        self.assertEqual(result["channel_attributed_transactions"]["erco227"], 1)
        self.assertEqual(result["offer_attributed_chf_transactions"][OFFER], 2)
        self.assertEqual(result["offer_attributed_approved_chf_transactions"][OFFER], 1)

    def test_leads_declined_and_non_purchase_entries_cannot_be_reported_as_sales(self):
        lead = sale("lead", P)
        lead["type"] = "Lead"
        declined = sale("declined", S, status="declined")
        result = real_attribution([lead, declined], CATALOG)
        self.assertEqual(result["attributed_chf_transactions"], 0)
        self.assertEqual(result["attributed_approved_chf_transactions"], 0)

    def test_no_sales_remains_zero_and_duplicates_are_not_inflated(self):
        self.assertEqual(real_attribution([], CATALOG)["attributed_chf_transactions"], 0)
        row = sale("1", P)
        result = real_attribution([row,row], CATALOG)
        self.assertEqual(result["attributed_chf_transactions"], 1)

    def test_no_matching_publisher_catalog_produces_no_attribution(self):
        result = real_attribution([sale("1", P)], [{"id": OFFER, "affiliate_url": BASE.replace("3142204","999")}])
        self.assertEqual(result["attributed_chf_transactions"], 0)

    def test_public_site_uses_source_tagged_only_for_matching_source(self):
        from pathlib import Path
        html = Path("site/index.html").read_text()
        self.assertIn("channel_links", html)
        self.assertIn("get('src')", html)

if __name__ == "__main__":
    unittest.main()
