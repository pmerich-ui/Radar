import hashlib
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from PIL import Image
from src.conversion_optimizer import classify, collect, retry_variant, feedback
from src.buffer_worker import TARGET_CHANNELS, delivery_marker
from src.campaign_purchase import purchase_path, draw_purchase_qr
from src.product_campaign import purchase_script, image_ad
from src.awin_live_reporting import conversion_actions
from src.sales_first import category_rank

NOW = datetime(2026,12,22,12,tzinfo=timezone.utc)
TARGET = "erco227"
OFFER = "a"*24
def node(**kw):
    return dict(dict(id="test-post",status="sent",channelId=TARGET_CHANNELS[TARGET][1],
                     sentAt=(NOW-timedelta(days=3)).isoformat(),
                     metricsUpdatedAt=(NOW-timedelta(hours=8)).isoformat(),
                     text="Werbung | Affiliate-Link · https://pmerich-ui.github.io/Radar/?src=erco227&offer="+OFFER+"#angebote",
                     assets=[{"__typename":"VideoAsset"}],
                     metrics=[{"type":"views","unit":"count","value":120},
                              {"type":"averageTimeWatched","unit":"count","value":1.5}]),**kw)

class ConversionTests(unittest.TestCase):
    def test_low_retention_only_for_actual_owned_video(self):
        result=classify([node()],TARGET,{"test-post"},NOW)
        self.assertEqual(result["hook"],"LOW_RETENTION")
        self.assertEqual(result["weak_offers"][OFFER],[hashlib.sha256(b"test-post").hexdigest()])
        self.assertNotIn("test-post",json.dumps(result))
        self.assertEqual(classify([node()],TARGET,set(),NOW)["hook"],"NO_MATURE_SAMPLE")

    def test_no_invented_metrics(self):
        for item in (node(metrics=[]),node(metricsUpdatedAt=(NOW-timedelta(days=3)).isoformat()),
                     node(assets=[{"__typename":"ImageAsset"}]),
                     node(sentAt=(NOW-timedelta(hours=1)).isoformat()),
                     node(metrics=[{"type":"views","unit":"count","value":99},{"type":"averageTimeWatched","unit":"count","value":1}])):
            self.assertEqual(classify([item],TARGET,{"test-post"},NOW)["hook"],"NO_MATURE_SAMPLE")
        self.assertEqual(classify([node(text="Werbung | Affiliate-Link · anderes Angebot")],TARGET,{"test-post"},NOW)["weak_offers"],{})

    def test_api_failure_does_not_gate(self):
        with TemporaryDirectory() as td:
            with patch("src.conversion_optimizer.read_claims",return_value=["test-post"]):
                result=collect(td,NOW,lambda q: (_ for _ in ()).throw(RuntimeError("missing scope")))
            self.assertEqual(result["channels"][TARGET]["hook"],"METRICS_UNAVAILABLE")
            self.assertEqual(feedback(td,NOW),{})

    def test_retry_only_matching_durable_content_and_post(self):
        with TemporaryDirectory() as td:
            root=Path(td)
            key,digest="b"*64,"c"*64
            (root/"content-locks").mkdir()
            (root/"content-locks"/(key+".json")).write_text(json.dumps({"content_key":key,"sha256":digest}))
            marker=delivery_marker(root,digest,TARGET)
            marker.parent.mkdir()
            marker.write_text(json.dumps({"status":"SCHEDULED","sha256":digest,"post_id":"test-post"}))
            hints={TARGET:classify([node()],TARGET,{"test-post"},NOW)}
            self.assertTrue(retry_variant(root,key,TARGET,OFFER,hints))
            self.assertFalse(retry_variant(root,key,TARGET,"b"*24,hints))
            self.assertFalse(retry_variant(root,key,"dy3ko4nveu0o",OFFER,hints))
            marker.write_text(json.dumps({"status":"POST_REQUESTED","sha256":digest,"post_id":"test-post"}))
            self.assertFalse(retry_variant(root,key,TARGET,OFFER,hints))

    def test_real_rendered_product_and_exact_qr_in_final_scene(self):
        with TemporaryDirectory() as td:
            root=Path(td)
            photo=root/"fixture.png"
            Image.new("RGB",(600,600),"#aaeecc").save(photo)
            base=dict(title="Testprodukt",merchant="Shop",merchant_id="42",aw_product_id="123",
                      affiliate_url="https://www.awin1.com/pclick.php?p=123&a=3142204&m=42",
                      campaign_channel=TARGET)
            hashes=set()
            for variant in ("price_first","product_first","detail_first"):
                brief=dict(base,conversion_variant=variant)
                purchase=purchase_path(brief,TARGET)
                script=purchase_script(brief,Decimal("19.90"))
                self.assertEqual(sum(s["seconds"] for s in script),18)
                self.assertEqual(script[0]["seconds"],2)
                for scene in script:
                    path=root/(variant+"-"+scene["scene"]+".png")
                    image_ad(brief,photo,Decimal("19.90"),path,scene["scene"],script)
                    with Image.open(path) as pic:
                        self.assertEqual(pic.size,(1080,1920))
                        self.assertEqual(pic.getpixel((500,820)),(170,238,204))
                        if scene["scene"]=="cta":
                            qr=Image.new("RGB",(1080,1920))
                            size=draw_purchase_qr(qr,purchase["url"],80,1170,340)
                            box=(80,1170,80+size,1170+size)
                            self.assertEqual(pic.crop(box).tobytes(),qr.crop(box).tobytes())
                        if scene["scene"]=="hook":
                            hashes.add(hashlib.sha256(pic.tobytes()).hexdigest())
            self.assertEqual(len(hashes),3)

    def test_prefer_categories_but_not_filter(self):
        self.assertLess(category_rank({"product_name":"Küchenhelfer"}),category_rank({"product_name":"Sonstiges"}))
        self.assertIn("CLICK_DATA_UNVERIFIED",conversion_actions({}))
        self.assertIn("TRANSACTION_DATA_UNVERIFIED",conversion_actions({"transactions":{"status":"UNVERIFIED"}}))
        self.assertIn("PRIORITIZE_PRODUCT_FIRST_AND_CLICKABLE_PURCHASE_PATH",conversion_actions({"performance":{"clicks":0},"transactions":{}}))
        self.assertIn("EXPLORE_NEW_AFFORDABLE_PRODUCTS_AND_HOOKS",conversion_actions({"transactions":{}}))
