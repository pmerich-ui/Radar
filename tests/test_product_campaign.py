import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from PIL import Image
from src.product_campaign import produce, image_ad, purchase_script
from decimal import Decimal


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class CampaignTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.photo = self.root / "fixture.png"
        Image.new("RGB", (600, 600), "#aaeecc").save(self.photo)
        self.brief = dict(title="TEST FIXTURE", merchant="Test", product_url="https://example.com/item",
                          affiliate_url="https://www.awin1.com/fixture", currency="CHF", price="19.90",
                          swiss_delivery=True, checked_at=datetime.now(timezone.utc).isoformat(),
                          photo=self.photo.name, photo_sha256=sha(self.photo),
                          price_evidence="fixture", delivery_evidence="fixture", rights_evidence="fixture",
                          affiliate_evidence="fixture")

    def run_brief(self):
        manifest = self.root / "manifest.json"
        manifest.write_text(json.dumps(self.brief), encoding="utf-8")
        return produce(manifest, self.root / "out")

    def test_image_independent_of_audio(self):
        r = self.run_brief()
        self.assertEqual(r["status"], "IMAGE_EVIDENCE_PENDING")
        self.assertFalse(r["publishable"])
        with Image.open(self.root / "out" / r["image"]) as image:
            self.assertEqual(image.size, (1080, 1920))
        self.assertEqual(self.run_brief(), r)

    def test_missing_rights_blocks(self):
        del self.brief["rights_evidence"]
        with self.assertRaisesRegex(ValueError, "MISSING_RIGHTS_EVIDENCE"):
            self.run_brief()

    def test_stale_price_blocks(self):
        self.brief["checked_at"] = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
        with self.assertRaisesRegex(ValueError, "STALE_PRICE_EVIDENCE"):
            self.run_brief()

    def test_changed_asset_blocks(self):
        self.brief["photo_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "ASSET_HASH_MISMATCH"):
            self.run_brief()

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_video(self):
        audio = self.root / "fixture.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440", "-t", "2", str(audio)], check=True)
        self.brief.update(audio=audio.name, audio_sha256=sha(audio), audio_rights_evidence="fixture", video_concept="purchase_check")
        r = self.run_brief()
        self.assertEqual(r["status"], "EXTERNAL_EVIDENCE_PENDING", r)
        self.assertFalse(r["publishable"])
        self.assertEqual(sum(s["seconds"] for s in r["storyboard"]), 18)
        self.assertEqual(r["product_photo_scenes"], 4)
        self.assertEqual(r["product_photo_sha256"], sha(self.photo))
        self.assertEqual(r["storyboard"][0]["line"], "TEST FIXTURE")
        self.assertIn("Produktlink", r["storyboard"][-1]["line"])
        self.assertNotIn("creative_85_plus", r.get("requires", []))
        self.assertIn("affiliate_tracking_review", r.get("requires", []))

    def test_each_scripted_scene_contains_exact_photo(self):
        script = purchase_script(self.brief, Decimal("19.90"))
        for entry in script:
            target = self.root / (entry["scene"] + ".png")
            image_ad(self.brief, self.photo, Decimal("19.90"), target, entry["scene"], script)
            with Image.open(target) as img:
                self.assertEqual(img.getpixel((500, 820)), (170, 238, 204), entry["scene"])

    def test_primary_storyboard_is_distinct_with_exact_product(self):
        primary = dict(self.brief, campaign_channel="erco227", video_concept="product_showcase_main")
        secondary = dict(self.brief, video_concept="product_showcase")
        first = purchase_script(primary, Decimal("19.90"))
        second = purchase_script(secondary, Decimal("19.90"))
        self.assertNotEqual(first, second)
        self.assertEqual(sum(scene["seconds"] for scene in first), 18)
        for index, (a, b) in enumerate(zip(first, second)):
            left, right = self.root / f"a{index}.png", self.root / f"b{index}.png"
            image_ad(primary, self.photo, Decimal("19.90"), left, a["scene"], first)
            image_ad(secondary, self.photo, Decimal("19.90"), right, b["scene"], second)
            self.assertNotEqual(sha(left), sha(right))
            with Image.open(left) as img:
                self.assertEqual(img.getpixel((500, 820)), (170, 238, 204))

    def test_no_photo_never_creates_video(self):
        self.brief.pop("photo")
        self.brief.pop("photo_sha256")
        self.brief.update(visual_mode="original_typography", rights_evidence="original_typography_no_third_party_assets")
        audio = self.root / "fixture.wav"
        audio.write_bytes(b"test-only audio")
        self.brief.update(audio=audio.name, audio_sha256=sha(audio), audio_rights_evidence="fixture")
        result = self.run_brief()
        self.assertIsNone(result["video"])
        self.assertEqual(result["video_status"], "PRODUCT_PHOTO_REQUIRED_FOR_VIDEO")
