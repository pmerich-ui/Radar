import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageDraw
from src import buffer_delivery as b

class ImageDeliveryTest(unittest.TestCase):
    def test_formats(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ext in ("png","jpg","jpeg"):
                p=Path(tmp)/("image."+ext)
                im=Image.new("RGB",(1080,1920),"white")
                ImageDraw.Draw(im).rectangle((0,0,540,1920),fill="black")
                im.save(p)
                self.assertTrue(b.image_qa(p))
                p.write_bytes(b"invalid")
                self.assertFalse(b.image_qa(p))
    def test_image_mutation(self):
        def call(url,token,body,headers):
            self.assertIn(b'assets: [{image: {id:',body)
            return {"data":{"createPost":{"post":{"id":"test"}}}}
        self.assertEqual(b.schedule("asset","test","fake",call,kind="image")["id"],"test")
    def test_video_unchanged(self):
        def call(url,token,body,headers):
            self.assertIn(b'assets: [{video: {id:',body)
            return {"data":{"createPost":{"post":{"id":"test"}}}}
        self.assertEqual(b.schedule("asset","test","fake",call)["id"],"test")
