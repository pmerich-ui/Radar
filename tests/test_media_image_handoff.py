import hashlib
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from PIL import Image, ImageDraw

from src.media_handoff import stage


class ImageHandoffTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.checkout = self.root / "checkout"
        self.checkout.mkdir()
        self.asset = self.root / "offer.png"
        im = Image.new("RGB", (1080, 1920), "#102f42")
        ImageDraw.Draw(im).rectangle((100, 300, 900, 1400), fill="#e1f9a4")
        im.save(self.asset)
        self.receipt = self.root / "verified.json"
        self.evidence = {
            "sha256": hashlib.sha256(self.asset.read_bytes()).hexdigest(),
            "channel_handle": "dy3ko4nveu0o",
            "approved_at": datetime.now(timezone.utc).isoformat(),
            "caption": "Werbung · Angebotsdaten geprüft",
            "affiliate_ad": True, "rights_verified": True, "facts_verified": True,
            "publication_authorized": True, "price_verified": True,
            "delivery_verified": True, "affiliate_verified": True,
            "disclosure_verified": True
        }
        self.calls = []

    def git(self, root, *args):
        self.calls.append(args)
        return SimpleNamespace(stdout="dealradar-media" if args[0] == "branch" else "")

    def test_verified_image_stages_once(self):
        self.receipt.write_text(json.dumps(self.evidence))
        self.assertEqual(stage(self.asset, self.receipt, self.checkout, git_call=self.git), "STAGED")
        self.assertTrue((self.checkout / "ready/image.png").is_file())
        self.assertEqual(stage(self.asset, self.receipt, self.checkout, git_call=self.git), "ALREADY_STAGED")
        self.assertEqual(sum(a[0]=="push" for a in self.calls), 1)

    def test_image_replaces_only_locked_media(self):
        ready = self.checkout / "ready"
        ready.mkdir()
        old_bytes = b"old-video"
        old_hash = hashlib.sha256(old_bytes).hexdigest()
        (ready / "video.mp4").write_bytes(old_bytes)
        (ready / "receipt.json").write_text(json.dumps({"sha256": old_hash}))
        self.receipt.write_text(json.dumps(self.evidence))
        with self.assertRaisesRegex(ValueError, "READY_SLOT_OCCUPIED"):
            stage(self.asset,self.receipt,self.checkout,git_call=self.git)
        lock = self.checkout / "delivery-locks" / (old_hash + ".json")
        lock.parent.mkdir()
        lock.write_text(json.dumps({"status":"SCHEDULED"}))
        self.assertEqual(stage(self.asset,self.receipt,self.checkout,git_call=self.git),"STAGED")
        self.assertFalse((ready / "video.mp4").exists())
        self.assertTrue((ready / "image.png").exists())

    def test_affiliate_gate_still_blocks(self):
        self.evidence["affiliate_verified"] = False
        self.receipt.write_text(json.dumps(self.evidence))
        with self.assertRaisesRegex(ValueError, "AFFILIATE_EVIDENCE_REQUIRED"):
            stage(self.asset,self.receipt,self.checkout,git_call=self.git)
