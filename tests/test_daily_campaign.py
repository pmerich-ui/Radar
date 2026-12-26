import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch
from src.daily_campaign import run_daily, load_state

class DailyCampaignTest(unittest.TestCase):
    def test_parallel_formats_and_primary_first_across_runs(self):
        with tempfile.TemporaryDirectory() as d:
            state = Path(d)/"state.json"
            calls = []
            def render(*args, **kw):
                kind,target = kw["kind"],kw["target"]
                calls.append((kind,target,kw["render_limit"]))
                self.assertTrue(kw["require_photo"])
                self.assertIsNone(kw["stage_media"])
                # Simulate only two unrendered unique offers per channel.
                for i in range(min(2,kw["render_limit"])):
                    import hashlib
                    key = hashlib.sha256(f"{kind}:{target}:{i}".encode()).hexdigest()
                    if key not in kw["batch_seen"]:
                        kw["rendered"](kind,key,key)
                return {"render_failures":0}
            now=datetime(2026,12,17,11,tzinfo=timezone.utc)
            with patch("src.daily_campaign._run_kind",side_effect=render), patch("src.daily_campaign.run_dual",return_value={"status":"STAGED"}) as handoff:
                first=run_daily("feed","proof","out",d,state_path=state,now=now)
                second=run_daily("feed","proof","out",d,state_path=state,now=now+timedelta(hours=1))
                self.assertEqual(first["daily_images_rendered"],4)
                self.assertEqual(first["daily_videos_rendered"],3)
                self.assertEqual(second["new_distinct_images"],0)
                self.assertEqual(second["new_distinct_videos"],1)
                self.assertEqual(calls[0][:2],("image","erco227"))
                self.assertEqual(handoff.call_count,2)
                self.assertTrue(handoff.call_args.kwargs["require_photo"])
            self.assertEqual(load_state(state,"2026-12-18")["image"],{})
    def test_daily_caps_and_one_handoff(self):
        with tempfile.TemporaryDirectory() as d:
            state=Path(d)/"state.json"
            def render(*args,**kw):
                import hashlib
                for i in range(kw["render_limit"]):
                    k=hashlib.sha256(f"{kw['kind']}:{len(kw['batch_seen'])}".encode()).hexdigest()
                    kw["rendered"](kw["kind"],k,k)
                return {}
            with patch("src.daily_campaign._run_kind",side_effect=render),patch("src.daily_campaign.run_dual",return_value={"status":"WAITING_FOR_DELIVERY"}) as handoff:
                for h in range(4):
                    result=run_daily("feed","proof","out",d,state_path=state,now=datetime(2026,12,17,h,tzinfo=timezone.utc))
                self.assertEqual(result["daily_images_rendered"],50)
                self.assertEqual(result["daily_videos_rendered"],10)
                self.assertEqual(handoff.call_count,4)

    def test_real_image_renderer_two_distinct_product_variants(self):
        import csv, hashlib, json
        from PIL import Image, ImageDraw
        from src.verified_product_media import _run_kind
        from src.buffer_delivery import image_qa
        now=datetime.now(timezone.utc)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            photo=root/"fixture.png"
            im=Image.new("RGB",(650,650),"white")
            ImageDraw.Draw(im).rectangle((100,100,550,550),fill=(20,120,180))
            im.save(photo)
            digest=hashlib.sha256(photo.read_bytes()).hexdigest()
            row=dict(merchant_id="123",aw_product_id="456",currency="CHF",in_stock="true",
                     search_price="19.90",aw_deep_link="https://www.awin1.com/pclick.php?p=456&a=3142204&m=123",
                     merchant_deep_link="https://example.com/product",merchant_image_url="https://example.com/image.png",
                     product_name="TEST FIXTURE",merchant_name="TEST",last_updated=now.isoformat())
            proof=dict(merchant_id="123",aw_product_id="456",price="19.90",product_url=row["merchant_deep_link"],
                       affiliate_url=row["aw_deep_link"],image_url=row["merchant_image_url"],checked_at=now.isoformat(),
                       price_evidence="test",delivery_evidence="test",affiliate_evidence="test",swiss_delivery=True,
                       rights_evidence="test fixture only",photo=photo.name,photo_sha256=digest)
            feed=root/"feed.csv"; evidence=root/"proof.json"
            with feed.open("w",newline="") as f:
                writer=csv.DictWriter(f,fieldnames=row); writer.writeheader(); writer.writerow(row)
            evidence.write_text(json.dumps({"123:456":proof}))
            seen={}
            for target in ("erco227","dy3ko4nveu0o"):
                result=_run_kind(feed,evidence,root/"output",root/"checkout",now=now,kind="image",
                    target=target,stage_media=None,require_photo=True,batch_seen=seen,
                    rendered=lambda kind,key,sha:seen.update({key:sha}))
                self.assertEqual(result["images_rendered"],1)
            self.assertEqual(len(set(seen.values())),2)
            self.assertEqual(len(list((root/"output").glob("*.png"))),2)
            for file in (root/"output").glob("*.png"):
                self.assertTrue(image_qa(file))
                with Image.open(file) as rendered:
                    self.assertEqual(rendered.getpixel((500,800)),(20,120,180))

    def test_image_priority_after_video_and_batch_failure(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root/"ready").mkdir()
            (root/"ready"/"video.mp4").touch()
            calls = []
            def render(*args, **kw):
                calls.append(kw["kind"])
                if kw["kind"] == "image":
                    raise RuntimeError("optional image batch")
                return {}
            with patch("src.daily_campaign._run_kind", side_effect=render), patch("src.daily_campaign.run_dual", return_value={"status":"STAGED"}) as handoff:
                result = run_daily("feed","proof","out",root,state_path=root/"state.json",now=datetime(2026,12,26,12,tzinfo=timezone.utc))
                self.assertIn("video", calls)
                self.assertTrue(handoff.call_args.kwargs["prefer_image"])
                self.assertEqual(result["batch_render_failures"],2)
