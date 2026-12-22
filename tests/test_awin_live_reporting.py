import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.awin_live_reporting import all_payments, payment_history_status, main

class PaymentHistoryTests(unittest.TestCase):
    def test_empty_is_success(self):
        answer = all_payments("/payments", "fixture", lambda p,t,q: {"total":0,"offset":0,"results":[]})
        self.assertEqual(payment_history_status(answer), "AWIN_PAYMENT_HISTORY_EMPTY_VERIFIED")

    def test_nonempty_status_has_no_amounts(self):
        row = {"paymentId":"712","amount":{"amount":"123.45","currency":"CHF"}}
        result = all_payments("/payments", "fixture", lambda p,t,q: {"total":1,"offset":0,"results":[row]})
        self.assertEqual(payment_history_status(result), "AWIN_PAYMENT_HISTORY_VERIFIED_PRIVATE")
        self.assertEqual(str(result["paid_by_awin"]["CHF"]), "123.45")

    def test_partial_or_invalid_cannot_be_empty(self):
        for page in ({"total":1,"offset":0,"results":[]},
                     {"total":0,"offset":1,"results":[]},
                     {"total":False,"offset":0,"results":[]},
                     {"total":0,"offset":0,"results":[{"paymentId":"1"}]}):
            with self.subTest(page=page), self.assertRaises(ValueError):
                all_payments("/payments", "fixture", lambda p,t,q: page)
        with self.assertRaises(ValueError):
            payment_history_status({"count":0,"complete_history":False,"paid_by_awin":{}})

    def test_payment_error_fails_whole_workflow(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {
                "AWIN_API_TOKEN":"fixture","AWIN_PAT":"fixture",
                "AWIN_REPORT_PATH":str(Path(temp)/"report.json")}), \
                patch("src.awin_live_reporting.read", return_value=[]), \
                patch("src.awin_live_reporting.all_payments", side_effect=ValueError("private")), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(), 1)
            self.assertIn("AWIN_PAYMENTS_READ_FAILED", out.getvalue())
            self.assertNotIn("AWIN_PAYMENT_HISTORY_EMPTY_VERIFIED", out.getvalue())
            self.assertEqual(json.loads((Path(temp)/"report.json").read_text())["payments"]["status"], "UNVERIFIED")
