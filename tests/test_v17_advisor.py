import unittest
from src.v17_advisor import diagnose
class AdvisorTest(unittest.TestCase):
    def test_idle_is_advice_not_gate(self):
        r=diagnose({}, "EXISTING_DELIVERY_LOCK_RECONCILE_ONLY", True, 35)
        self.assertTrue(r["advisory_only"])
        self.assertIn("EXPAND_VERIFIED_PHOTO_PRODUCT_DISCOVERY",r["actions"])
        self.assertIn("SALES_EVIDENCE_UNAVAILABLE",r["actions"])
    def test_verified_zero(self):
        r=diagnose({}, "SCHEDULED", True, 0, {"status":"AWIN_LEDGER_ENCRYPTED_SAVED","transactions_observed_180d":0})
        self.assertIn("REVIEW_PURCHASE_PATH_AND_OFFER_DIVERSITY",r["actions"])
