import json
import unittest
from datetime import datetime, timedelta, timezone
from src.production_acceptance import assess

NOW = datetime(2026, 12, 11, 15, 0, tzinfo=timezone.utc)
OFFER = {
    "id": "4fb77f63488af6719c948815", "currency": "CHF",
    "available": True, "price": 699,
    "affiliate_url": "https://www.awin1.com/cread.php?awinmid=132251&awinaffid=3142204&ued=https%3A%2F%2Fai-eyewear.ch%2Feven-g2-kaufen%2F",
    "checked_at": (NOW-timedelta(minutes=20)).isoformat(),
    "expires_at": (NOW+timedelta(hours=4)).isoformat()
}
RELEASE = {
    "version": 1, "offer_id": OFFER["id"],
    "posts": [
        {"channel": "dy3ko4nveu0o", "buffer_post_id": "6b1c0a799c37ae59d605c165",
         "public_url": "https://www.tiktok.com/@dy3ko4nveu0o/video/7718055346295622945",
         "verification_source": "firecrawl_live_page_http200_handle_title"},
        {"channel": "erco227", "buffer_post_id": "6b1c0a87412261e9606086f4",
         "public_url": "https://www.tiktok.com/@erco227/video/7718055401744387361",
         "verification_source": "firecrawl_live_page_http200_handle_title"},
    ]
}
LEDGER = {"status": "AWIN_LEDGER_ENCRYPTED_SAVED",
          "transactions_observed_180d": 0, "approved_chf_transactions": 0}


class ProductionAcceptanceTests(unittest.TestCase):
    def test_two_independent_tiktok_live_pages_and_approved_current_product(self):
        status = assess(RELEASE, [OFFER], LEDGER, now=NOW)
        self.assertEqual(status["status"], "AFFILIATE_DISTRIBUTION_VERIFIED_SALES_PENDING")
        self.assertTrue(status["affiliate_distribution_verified"])
        self.assertFalse(status["awin_sales_observed"])
        self.assertFalse(status["campaign_sale_attribution_verified"])

    def test_buffer_sent_claim_alone_not_proof(self):
        release = json.loads(json.dumps(RELEASE))
        release["posts"][0]["verification_source"] = "buffer_sent"
        self.assertEqual(assess(release, [OFFER], LEDGER, now=NOW)["status"],
                         "PRODUCTION_NOT_YET_VERIFIED")

    def test_wrong_channel_or_video_link_blocks(self):
        release = json.loads(json.dumps(RELEASE))
        release["posts"][1]["public_url"] = RELEASE["posts"][0]["public_url"]
        self.assertEqual(assess(release, [OFFER], LEDGER, now=NOW)["status"],
                         "PRODUCTION_NOT_YET_VERIFIED")

    def test_expired_or_missing_catalog_reverts_claim(self):
        expired = assess(RELEASE, [OFFER], LEDGER, now=NOW+timedelta(hours=6))
        self.assertEqual(expired["status"], "AFFILIATE_DISTRIBUTION_VERIFIED_OFFER_RECHECK_REQUIRED")
        self.assertTrue(expired["affiliate_distribution_verified"])
        self.assertFalse(expired["current_offer_verified"])
        self.assertEqual(assess(RELEASE, [], LEDGER, now=NOW)["status"],
                         "PRODUCTION_NOT_YET_VERIFIED")

    def test_missing_awin_data_never_means_zero_sales(self):
        result = assess(RELEASE, [OFFER], {}, now=NOW)
        self.assertEqual(result["status"], "AFFILIATE_DISTRIBUTION_VERIFIED_SALES_UNVERIFIED")
        self.assertFalse(result["awin_sales_observed"])

    def test_actual_awin_commissions_still_do_not_prove_tiktok_attribution(self):
        result = assess(RELEASE, [OFFER], dict(LEDGER, transactions_observed_180d=1,
                          approved_chf_transactions=1), now=NOW)
        self.assertEqual(result["status"], "AWIN_APPROVED_CHF_COMMISSIONS_ATTRIBUTION_UNPROVEN")
        self.assertTrue(result["awin_sales_observed"])
        self.assertTrue(result["awin_approved_chf_commissions_observed"])
        self.assertFalse(result["campaign_sale_attribution_verified"])

    def test_actual_clickref_matched_approved_chf_sale_is_channel_attributed_only(self):
        result = assess(RELEASE, [OFFER], dict(
            LEDGER, transactions_observed_180d=1, approved_chf_transactions=1,
            attributed_chf_transactions=1, attributed_approved_chf_transactions=1,
            offer_attributed_chf_transactions={OFFER["id"]:1},
            offer_attributed_approved_chf_transactions={OFFER["id"]:1}
        ), now=NOW)
        self.assertEqual(result["status"], "AWIN_APPROVED_CHF_CHANNEL_LINK_ATTRIBUTED_POST_UNPROVEN")
        self.assertTrue(result["channel_link_sale_attribution_verified"])
        self.assertTrue(result["channel_link_approved_commission_verified"])
        self.assertFalse(result["campaign_sale_attribution_verified"])

    def test_other_product_sale_cannot_claim_this_tiktok_campaign(self):
        result = assess(RELEASE, [OFFER], dict(
            LEDGER, transactions_observed_180d=1, approved_chf_transactions=1,
            attributed_chf_transactions=1, attributed_approved_chf_transactions=1,
            offer_attributed_chf_transactions={"f"*24:1},
            offer_attributed_approved_chf_transactions={"f"*24:1}
        ), now=NOW)
        self.assertFalse(result["channel_link_sale_attribution_verified"])
        self.assertFalse(result["channel_link_approved_commission_verified"])
        self.assertEqual(result["status"], "AWIN_APPROVED_CHF_COMMISSIONS_ATTRIBUTION_UNPROVEN")

    def test_false_or_inconsistent_attribution_counts_are_ignored(self):
        result = assess(RELEASE, [OFFER], dict(
            LEDGER, transactions_observed_180d=0, approved_chf_transactions=0,
            attributed_chf_transactions=1, attributed_approved_chf_transactions=1
        ), now=NOW)
        self.assertFalse(result["channel_link_sale_attribution_verified"])
        self.assertFalse(result["channel_link_approved_commission_verified"])

    def test_pending_awin_transaction_not_approved_sale(self):
        result = assess(RELEASE, [OFFER], dict(LEDGER, transactions_observed_180d=1,
                          approved_chf_transactions=0), now=NOW)
        self.assertEqual(result["status"], "AWIN_TRANSACTIONS_RECORDED_APPROVAL_PENDING")
        self.assertFalse(result["awin_approved_chf_commissions_observed"])

    def test_untrusted_historical_commission_marker_fails_closed(self):
        result = assess(RELEASE, [OFFER], dict(LEDGER, transactions_observed_180d=-1,
                          approved_chf_transactions=1), now=NOW)
        self.assertEqual(result["status"], "AFFILIATE_DISTRIBUTION_VERIFIED_SALES_UNVERIFIED")


if __name__ == "__main__":
    unittest.main()
