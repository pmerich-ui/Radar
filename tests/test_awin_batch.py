import unittest
from src.awin_batch import normalize

def row(i=1, **kw):
    return dict(dict(merchant_id="123", merchant_product_id=str(i),
        product_name="Test", currency="CHF", search_price="12.30",
        aw_deep_link="https://www.awin1.com/cread.php?a=1"), **kw)

class BatchTests(unittest.TestCase):
    def test_batch(self):
        r = normalize((row(i) for i in range(657)), {"123"})
        self.assertEqual(r["rows_scanned"], 657)
        self.assertEqual(len(r["candidates"]), 500)
        self.assertEqual(r["publishable_deals"], 0)
    def test_reject(self):
        rows = [row(search_price=p) for p in ["NaN","Infinity","-1","1.001"]]
        rows += [row(merchant_id="456"), row(currency="EUR"),
                 row(aw_deep_link="https://awin1.com@evil.example/"),
                 row(aw_deep_link="https://awin1.com:444/")]
        self.assertEqual(normalize(rows, {"123"})["rejected"], len(rows))
    def test_dedup(self):
        r = normalize([row(), row()], {"123"})
        self.assertEqual(r["retained_duplicates"], 1)
        self.assertEqual(r["candidates"][0]["price_chf"], "12.30")
        self.assertTrue(r["candidates"][0]["needs_price_verification"])
    def test_no_joined(self):
        self.assertEqual(normalize([row()], set())["candidates"], [])
