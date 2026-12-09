import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone
from src.product_campaign import validate, image_ad
from PIL import Image

class OriginalGraphicsTest(unittest.TestCase):
    def test_original_graphic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            brief=dict(title="Testprodukt",merchant="Testshop",product_url="https://example.com/product",affiliate_url="https://www.awin1.com/test",checked_at=datetime.now(timezone.utc).isoformat(),price_evidence="test fixture",delivery_evidence="test fixture",affiliate_evidence="test fixture",rights_evidence="original_typography_no_third_party_assets",visual_mode="original_typography",currency="CHF",swiss_delivery=True,price="29.90")
            photo,audio,price=validate(brief,root)
            self.assertIsNone(photo)
            target=root/"ad.png"
            image_ad(brief,photo,price,target)
            with Image.open(target) as im:
                self.assertEqual(im.size,(1080,1920))
            brief["photo"]="unverified.png"
            with self.assertRaises(ValueError):
                validate(brief,root)
