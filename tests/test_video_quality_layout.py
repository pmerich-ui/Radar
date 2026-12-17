"""Offline regression tests; no publisher or affiliate account access."""
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from src.growth_handoff import LESSONS, slide
from src.producer import CATALOG, slide as catalog_slide, render
from src.video_qa_agent import inspect


class VideoQualityLayoutTest(unittest.TestCase):
    def test_every_existing_guide_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"frame.png"
            for item in LESSONS:
                for stage in range(3):
                    with self.subTest(topic=item[0],stage=stage):
                        slide(item,stage,42,path)
                        with Image.open(path) as image:
                            self.assertEqual(image.size,(1080,1920))

    def test_every_catalog_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"frame.png"
            for item in CATALOG:
                for stage in range(3):
                    with self.subTest(topic=item[1],stage=stage):
                        catalog_slide(item,stage,42,path)
                        with Image.open(path) as image:
                            self.assertEqual(image.size,(1080,1920))

    def test_actual_guide_mp4(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"guide.mp4"
            info=render(LESSONS[0],path,drawer=slide)
            self.assertEqual(info["duration"],16)
            self.assertEqual(inspect(path)["status"],"TECHNICAL_PASS")
