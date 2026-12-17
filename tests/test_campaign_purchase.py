import hashlib
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit, parse_qs
from decimal import Decimal
from PIL import Image
from reportlab.graphics.barcode.qr import QrCodeWidget
from src.campaign_purchase import purchase_path
from src.product_campaign import image_ad
from src.buffer_delivery import image_qa

class PurchasePathTest(unittest.TestCase):
    def brief(self):
        return dict(merchant_id="123",aw_product_id="456",title="TEST ORIGINAL",merchant="Fixture",
                    affiliate_url="https://www.awin1.com/pclick.php?p=456&a=3142204&m=123",
                    campaign_channel="erco227")
    def test_exact_affiliate_and_channel(self):
        b=self.brief()
        for channel,code in (("erco227","s"),("dy3ko4nveu0o","p")):
            route=purchase_path(b,channel)
            q=parse_qs(urlsplit(route["url"]).query)
            self.assertEqual(q,{"src":[channel],"offer":[route["offer_id"]]})
            a=parse_qs(urlsplit(route["affiliate"]).query)
            self.assertEqual(a["a"],["3142204"])
            self.assertEqual(a["p"],["456"])
            self.assertEqual(a["clickref"],["dr_"+code+"_"+route["offer_id"]])
        b["affiliate_url"]=b["affiliate_url"].replace("3142204","1234567")
        with self.assertRaises(ValueError): purchase_path(b,"erco227")
    def test_qr_on_real_render_matches_exact_payload(self):
        b=self.brief()
        with TemporaryDirectory() as d:
            photo=Path(d)/"fixture.png"; Image.new("RGB",(600,600),"#127dac").save(photo)
            hashes=set()
            for channel in ("erco227","dy3ko4nveu0o"):
                route=purchase_path(b,channel)
                brief=dict(b,campaign_channel=channel,image_purchase_url=route["url"],image_purchase_code=route["code"])
                path=Path(d)/(channel+".png")
                image_ad(brief,photo,Decimal("19.90"),path)
                self.assertTrue(image_qa(path))
                hashes.add(hashlib.sha256(path.read_bytes()).hexdigest())
                widget=QrCodeWidget(route["url"],barLevel="M");widget.qr.make()
                n=widget.qr.getModuleCount();scale=300//(n+8)
                with Image.open(path) as actual:
                    for row,line in enumerate(widget.qr.modules):
                        for col,active in enumerate(line):
                            pixel=actual.getpixel((80+(col+4)*scale+scale//2,1200+(row+4)*scale+scale//2))
                            self.assertEqual(pixel,(0,0,0) if active else (255,255,255))
                    self.assertEqual(actual.getpixel((80,1200)),(255,255,255))
            self.assertEqual(len(hashes),2)
            invalid=dict(brief,image_purchase_url=route["url"].replace("offer=","offer=wrong"))
            with self.assertRaises(ValueError): image_ad(invalid,photo,Decimal("19.90"),path)

if __name__=="__main__":unittest.main()
