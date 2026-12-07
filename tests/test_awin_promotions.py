import unittest
from src.awin_promotions import collect


class OffersTest(unittest.TestCase):
    def test_filters_joined_swiss_and_tracking(self):
        good = {"promotionId":1, "advertiser":{"joined":True}, "regions":{"list":[{"countryCode":"CH"}]},
                "url":"https://example.com/item", "urlTracking":"https://www.awin1.com/test"}
        bad_membership = dict(good, promotionId=2, advertiser={"joined":False})
        bad_country = dict(good, promotionId=3, regions={"list":[{"countryCode":"DE"}]})
        bad_link = dict(good, promotionId=4, urlTracking="https://example.com/tracking")
        summary, results = collect("123", "fixture", lambda *args: {"promotions":[good,good,bad_membership,bad_country,bad_link]})
        self.assertEqual(summary["candidate_count"], 1)
        self.assertEqual(len(results), 1)
        self.assertNotIn("urlTracking", summary)
        self.assertFalse(summary["publishable"])

    def test_missing_credentials(self):
        summary, results = collect("", "", lambda *args: self.fail("must not call API"))
        self.assertEqual(summary["status"], "BLOCKED")
        self.assertEqual(results, [])

    def test_bad_response(self):
        summary, results = collect("123", "fixture", lambda *args: {"error":"sensitive"})
        self.assertEqual(summary["status"], "BLOCKED")
        self.assertNotIn("sensitive", str(summary))
