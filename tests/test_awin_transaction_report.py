import unittest
from src.awin_transaction_report import summarize

class TransactionReportTests(unittest.TestCase):
    def test_status_currency(self):
        rows = [{"id":1,"commissionStatus":"pending","commissionAmount":{"currency":"CHF","amount":"1.25"}},
                {"id":2,"commissionStatus":"pending","commissionAmount":{"currency":"CHF","amount":"2.75"}},
                {"id":3,"commissionStatus":"approved","commissionAmount":{"currency":"EUR","amount":"3"}}]
        result = summarize(rows)
        self.assertEqual(result[1]["commission"], "4.00")
        self.assertEqual(result[0]["currency"], "EUR")
    def test_duplicate(self):
        row = {"id":1,"commissionStatus":"pending","commissionAmount":{"currency":"CHF","amount":"1"}}
        with self.assertRaises(ValueError):
            summarize([row,row])
    def test_empty(self):
        self.assertEqual(summarize([]), [])
