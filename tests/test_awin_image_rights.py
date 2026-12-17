import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from src.awin_image_rights import bind_photo, joined_ids, SOURCE, POLICY

class ImageRightsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        b = io.BytesIO()
        Image.new("RGB", (400, 400), "green").save(b, format="PNG")
        self.raw = b.getvalue()
        self.row = {"merchant_id":"42", "aw_product_id":"9", "merchant_image_url":"https://example.com/photo.png", "dealradar_image_source":SOURCE}
    def test_exact_image_rights_and_hash(self):
        p = bind_photo(self.row, self.root, {"42"}, reader=lambda url: self.raw)
        self.assertEqual(p["photo_sha256"], hashlib.sha256(self.raw).hexdigest())
        self.assertEqual((self.root/p["photo"]).read_bytes(), self.raw)
        self.assertIn(POLICY, p["rights_evidence"])
    def test_curated_or_unjoined_never_downloaded(self):
        def fail(url):
            self.fail("unexpected network")
        self.assertIsNone(bind_photo(self.row, self.root, {"43"}, reader=fail))
        self.assertIsNone(bind_photo(dict(self.row, dealradar_image_source=""), self.root, {"42"}, reader=fail))
    def test_invalid_image_rejected(self):
        with self.assertRaises(OSError):
            bind_photo(self.row, self.root, {"42"}, reader=lambda url: b"not an image")
    def test_membership_read(self):
        p = self.root/"merchants.json"
        p.write_text(json.dumps({"status":"COMPLETED","merchants":[{"advertiser_id":"42","status_hint":"active"},{"advertiser_id":"43","status_hint":"hidden"}]}))
        self.assertEqual(joined_ids(p), {"42"})

if __name__ == "__main__":
    unittest.main()
