import hashlib
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from src.media_handoff import stage

class HandoffTests(unittest.TestCase):
    def test_stage_and_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            checkout=root/"checkout"
            checkout.mkdir()
            video=root/"source.mp4"
            video.write_bytes(b"mock test only")
            receipt=root/"source.json"
            evidence=dict(sha256=hashlib.sha256(video.read_bytes()).hexdigest(),channel_handle="dy3ko4nveu0o",approved_at=datetime.now(timezone.utc).isoformat(),caption="Test only",affiliate_ad=False,rights_verified=True,facts_verified=True,publication_authorized=True,private_evidence="never copy")
            receipt.write_text(json.dumps(evidence))
            calls=[]
            def git(root,*args):
                calls.append(args)
                return SimpleNamespace(stdout="dealradar-media" if args[0]=="branch" else "")
            qa=lambda p: {"status":"TECHNICAL_PASS"}
            self.assertEqual(stage(video,receipt,checkout,qa,git),"STAGED")
            self.assertEqual((checkout/"ready/video.mp4").read_bytes(),video.read_bytes())
            self.assertNotIn("private_evidence",json.loads((checkout/"ready/receipt.json").read_text()))
            self.assertEqual(stage(video,receipt,checkout,qa,git),"ALREADY_STAGED")
            self.assertEqual(sum(c[0]=="push" for c in calls),1)
            evidence["rights_verified"]=False
            receipt.write_text(json.dumps(evidence))
            with self.assertRaisesRegex(ValueError,"PUBLICATION_EVIDENCE_REQUIRED"):
                stage(video,receipt,checkout,qa,git)


    def test_expired_unclaimed_slot_can_be_replaced_but_claimed_slot_cannot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            checkout = root / "checkout"
            ready = checkout / "ready"
            ready.mkdir(parents=True)
            old = b"expired fixture"
            digest = hashlib.sha256(old).hexdigest()
            (ready / "video.mp4").write_bytes(old)
            (ready / "receipt.json").write_text(json.dumps({
                "sha256": digest, "approved_at": "2000-01-01T00:00:00+00:00"}))
            video = root / "new.mp4"
            video.write_bytes(b"fresh fixture")
            receipt = root / "new.json"
            receipt.write_text(json.dumps(dict(
                sha256=hashlib.sha256(video.read_bytes()).hexdigest(),
                channel_handle="dy3ko4nveu0o", approved_at=datetime.now(timezone.utc).isoformat(),
                caption="Fixture", affiliate_ad=True, rights_verified=True,
                facts_verified=True, publication_authorized=True, price_verified=True,
                delivery_verified=True, affiliate_verified=True, disclosure_verified=True)))
            def git(root, *args):
                return SimpleNamespace(stdout="dealradar-media" if args[0]=="branch" else "")
            qa = lambda p: {"status": "TECHNICAL_PASS"}
            lock = checkout / "delivery-locks" / (digest + ".json")
            lock.parent.mkdir()
            lock.write_text(json.dumps({"status": "CLAIMED"}))
            with self.assertRaisesRegex(ValueError, "READY_SLOT_OCCUPIED"):
                stage(video, receipt, checkout, qa, git)
            lock.unlink()  # Fixture only: simulate a never-claimed slot.
            self.assertEqual(stage(video, receipt, checkout, qa, git), "STAGED")
            self.assertEqual((ready / "video.mp4").read_bytes(), b"fresh fixture")
