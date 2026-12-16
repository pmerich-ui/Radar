import hashlib
import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch
from src.buffer_worker import current_offer, configure_destination
from src.verified_product_media import _key
from src.merchant_evidence_builder import _affiliate_from_feed
from src.media_handoff import expired_reservation
from src.awin_clickref_attribution import tagged_link
from src.production_health import record


class OperatingRepairs(unittest.TestCase):
    def test_product_mismatch(self):
        row = dict(aw_product_id="456", merchant_id="123",
                   aw_deep_link="https://www.awin1.com/pclick.php?p=999&a=3142204&m=123")
        self.assertFalse(_affiliate_from_feed(row))
        row["aw_product_id"] = "999"
        self.assertTrue(_affiliate_from_feed(row))
        link = tagged_link(row["aw_deep_link"], "a"*24, "dy3ko4nveu0o")
        self.assertIn("&clickref=dr_p_", link)
        row["aw_deep_link"] += "&p=999"
        self.assertFalse(_affiliate_from_feed(row))

    def test_price_key(self):
        row = dict(merchant_id=123, aw_product_id=456, price="19.90")
        self.assertEqual(_key(row,"image"), _key(dict(row,price=19.9),"image"))

    def test_wrong_channel_id(self):
        with patch("src.buffer_api.call", side_effect=[
            {"account":{"organizations":[{"id":"6aeccbd04fd516ebbbb34ca0"}]}},
            {"channels":[{"service":"tiktok","name":"dy3ko4nveu0o","id":"wrong"}]}]):
            with self.assertRaises(ValueError):
                configure_destination()

    def test_stale_offer_or_changed_price(self):
        now = datetime.now(timezone.utc)
        expires = (now+timedelta(hours=1)).isoformat()
        offer = dict(id="a", price=19.9, available=True, currency="CHF", affiliate_url="link",
                     checked_at=now.isoformat(), expires_at=expires)
        evidence = dict(offer_id="a", price_chf=19.9, expires_at=expires,
                        link_sha256=hashlib.sha256(b"link").hexdigest())
        self.assertTrue(current_offer(evidence,[offer],now))
        self.assertFalse(current_offer(evidence,[offer],now+timedelta(hours=1)))
        for change in [dict(price=21),dict(available=False),dict(affiliate_url="other")]:
            self.assertFalse(current_offer(evidence,[dict(offer,**change)],now))

    def test_expired_unclaimed_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for d in ("ready","content-locks","delivery-locks"):
                (root/d).mkdir()
            item = dict(content_key="x",sha256="a"*64,expires_at="2001-01-01T00:00:00+00:00")
            for p in ("ready/receipt.json","content-locks/x.json"):
                (root/p).write_text(json.dumps(item))
            self.assertTrue(expired_reservation(root,"x"))
            (root/"delivery-locks"/("a"*64+".json")).write_text("{}")
            self.assertFalse(expired_reservation(root,"x"))

    def test_health_separates_push(self):
        with tempfile.TemporaryDirectory() as tmp, patch("src.production_health.git") as git:
            git.return_value.stdout = "0"
            root = Path(tmp)
            (root/"catalog-synced.flag").touch()
            (root/"media-result.json").write_text('{"images_rendered":0}')
            (root/"delivery-result.json").write_text('{"status":"NO_APPROVED_MEDIA"}')
            with patch.dict("os.environ",RUNNER_TEMP=tmp,GITHUB_EVENT_NAME="push",GITHUB_RUN_ID="1"):
                record(root,datetime.now(timezone.utc))
            state = json.loads((root/"state/hourly-health.json").read_text())
            self.assertIsNone(state["last_schedule"])
            self.assertEqual(state["without_new_schedule"],0)
