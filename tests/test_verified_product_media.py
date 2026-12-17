import csv
import hashlib
import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch

from src.verified_product_media import run, rank_proven_rows, seasonal_rank, sales_price_rank

NOW = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc)


class VerifiedMediaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.feed = self.root / "feed.csv"
        self.proofs = self.root / "proof.json"
        self.checkout = self.root / "media"
        self.checkout.mkdir()
        self.output = self.root / "output"
        self.row = {
            "merchant_id": "123", "aw_product_id": "456", "currency": "CHF",
            "in_stock": "true", "search_price": "19.90",
            "aw_deep_link": "https://www.awin1.com/pclick.php?p=456&a=3142204&m=123",
            "merchant_deep_link": "https://shop.example/product/456",
            "merchant_image_url": "https://shop.example/pic.jpg",
            "product_name": "Fixture item", "merchant_name": "Fixture shop",
            "last_updated": (NOW - timedelta(minutes=10)).isoformat(),
        }
        self.proof = {
            "merchant_id": "123", "aw_product_id": "456",
            "price": "19.90", "product_url": self.row["merchant_deep_link"],
            "affiliate_url": self.row["aw_deep_link"], "image_url": self.row["merchant_image_url"],
            "checked_at": (NOW - timedelta(minutes=10)).isoformat(),
            "price_evidence": "fixture merchant price",
            "delivery_evidence": "fixture delivery",
            "affiliate_evidence": "fixture awin provider",
            "rights_evidence": "original_typography_no_third_party_assets",
            "visual_mode": "original_typography", "swiss_delivery": True,
        }
        self.write()

    def with_photo(self):
        from PIL import Image
        photo = self.root / "synthetic-test-fixture.png"
        Image.new("RGB", (600, 600), "red").save(photo)
        self.proof.update(visual_mode="merchant_photo", photo=photo.name,
                          photo_sha256=hashlib.sha256(photo.read_bytes()).hexdigest(),
                          rights_evidence="test-only photo rights fixture")
        self.write()

    def write(self):
        with self.feed.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(self.row))
            writer.writeheader()
            writer.writerow(self.row)
        self.proofs.write_text(json.dumps({"123:456": self.proof}))

    def fake_produce(self, manifest, output):
        image = Path(output) / "ad.png"
        image.write_bytes(b"valid only for stub")
        return {"image": "ad.png", "image_sha256": hashlib.sha256(image.read_bytes()).hexdigest()}

    def test_seasonal_ranking_respects_price_bands_and_dates(self):
        gift = {"product_name": "Weihnachtsgeschenk", "search_price": "19.90"}
        ordinary = {"product_name": "Kabel", "search_price": "19.90"}
        expensive = dict(gift, search_price="99")
        rows = [ordinary, expensive, gift]
        self.assertEqual(sorted(rows, key=lambda row: (
            sales_price_rank(row), seasonal_rank(row, NOW))), [gift, ordinary, expensive])
        self.assertEqual(seasonal_rank(gift, NOW.replace(month=1)), 0)
        self.assertEqual(seasonal_rank(ordinary, NOW.replace(month=1)), 0)
        self.assertEqual(seasonal_rank(ordinary, NOW.replace(day=25)), 0)

    def test_verified_sales_only_rank_affiliate_media_candidates(self):
        priority = self.root / "priority.json"
        priority.write_text(json.dumps([
            {"advertiser_id": "123", "approved_sales": 3},
            {"advertiser_id": "789", "approved_sales": 1}
        ]))
        rows = [{"merchant_id": "789"}, {"merchant_id": "123"}]
        self.assertEqual(rank_proven_rows(rows, priority)[0]["merchant_id"], "123")
        priority.write_text(json.dumps([
            {"advertiser_id": "123", "approved_sales": "unverified"}]))
        self.assertEqual(rank_proven_rows(rows, priority), rows)

    def test_stages_only_proven_image_with_affiliate_flags(self):
        receipts = []
        def capture(image, receipt, checkout):
            receipts.append(json.loads(Path(receipt).read_text()))
            return "STAGED"
        with patch("src.verified_product_media.produce", side_effect=self.fake_produce):
            result = run(self.feed, self.proofs, self.output, self.checkout, now=NOW, stage_media=capture)
        self.assertEqual(result["images_staged"], 1)
        self.assertEqual(result["images_rendered"], 1)
        self.assertTrue(receipts[0]["affiliate_verified"])
        self.assertIn("Werbung", receipts[0]["caption"])
        self.assertNotIn("price_evidence", receipts[0])

    def test_first_photo_qr_not_blocked_by_old_image_lock_but_never_repeated(self):
        from src.verified_product_media import _key, _run_kind
        self.with_photo()
        locks = self.checkout / "content-locks"
        locks.mkdir()
        old = locks / (_key(self.proof, "image") + ".json")
        old.write_text("{}")
        receipts = []
        def capture(media, receipt, checkout):
            data = json.loads(Path(receipt).read_text())
            receipts.append(data)
            (locks / (data["content_key"] + ".json")).write_text("{}")
            return "STAGED"
        with patch("src.verified_product_media.produce", side_effect=self.fake_produce):
            first = _run_kind(self.feed, self.proofs, self.output, self.checkout,
                              now=NOW, kind="image", require_photo=True, stage_media=capture)
            second = _run_kind(self.feed, self.proofs, self.output, self.checkout,
                               now=NOW, kind="image", require_photo=True, stage_media=capture)
        self.assertEqual(first["images_staged"], 1)
        self.assertEqual(second["images_staged"], 0)
        self.assertEqual(len(receipts), 1)
        self.assertTrue(old.exists())
        self.assertEqual(receipts[0]["content_key"], _key(self.proof, "image_product_qr_v1"))

    def test_existing_lock_prevents_duplicate_stage(self):
        digest = hashlib.sha256(b"valid only for stub").hexdigest()
        lock = self.checkout / "delivery-locks" / (digest + ".json")
        lock.parent.mkdir()
        lock.write_text(json.dumps({"status": "SCHEDULED"}))
        def never(*args):
            raise AssertionError("already delivered media must not be staged")
        with patch("src.verified_product_media.produce", side_effect=self.fake_produce):
            result = run(self.feed, self.proofs, self.output, self.checkout, now=NOW, stage_media=never)
        self.assertEqual(result["status"], "ALL_MEDIA_ALREADY_CLAIMED")

    def test_video_slot_uses_original_audio_and_technical_qa(self):
        self.with_photo()
        checked = NOW.replace(hour=12)
        seen = []
        def music(audio, seconds, seed):
            Path(audio).write_bytes(b"original audio fixture")
        def produce_video(manifest, output):
            brief = json.loads(Path(manifest).read_text())
            self.assertEqual(brief["audio_rights_evidence"], "dealradar_original_programmatic_synthesis")
            self.assertTrue(brief["audio_sha256"])
            video = Path(output) / "video.mp4"
            video.write_bytes(b"video fixture")
            return {"video": "video.mp4", "video_sha256": hashlib.sha256(video.read_bytes()).hexdigest(),
                    "technical_qa": {"status": "TECHNICAL_PASS"}, "product_photo_scenes": 4, "product_photo_sha256": self.proof["photo_sha256"]}
        def stage_video(path, receipt, checkout):
            seen.append(json.loads(Path(receipt).read_text()))
            self.assertEqual(Path(path).suffix, ".mp4")
            return "STAGED"
        with patch("src.verified_product_media.produce", side_effect=produce_video), \
             patch("src.producer.music", side_effect=music):
            result = run(self.feed, self.proofs, self.output, self.checkout,
                         now=checked, stage_media=stage_video)
        self.assertEqual(result["videos_rendered"], 1)
        self.assertEqual(result["videos_staged"], 1)
        self.assertEqual(len(seen[0]["content_key"]), 64)

    def test_video_qa_failure_does_not_publish(self):
        self.with_photo()
        checked = NOW.replace(hour=12)
        def fake_music(audio, seconds, seed):
            Path(audio).write_bytes(b"music")
        with patch("src.verified_product_media.produce",
                   return_value={"video": "broken.mp4", "video_sha256": "a" * 64,
                                 "technical_qa": {"status": "BLOCKED"}}), \
             patch("src.producer.music", side_effect=fake_music):
            result = run(self.feed, self.proofs, self.output, self.checkout,
                         now=checked, stage_media=lambda *a: (_ for _ in ()).throw(AssertionError()))
        self.assertEqual(result["videos_staged"], 0)

    def test_no_proof_no_render(self):
        self.proofs.write_text("{}")
        with patch("src.verified_product_media.produce") as produce:
            result = run(self.feed, self.proofs, self.output, self.checkout, now=NOW)
        produce.assert_not_called()
        self.assertEqual(result["status"], "NO_VERIFIED_MEDIA")

    def test_affordable_price_priority(self):
        from src.verified_product_media import sales_price_rank
        rows = [{"search_price": p} for p in ("699", "49", "19", "99")]
        self.assertEqual([r["search_price"] for r in sorted(rows, key=sales_price_rank)], ["19", "49", "99", "699"])

    def test_video_render_exception_does_not_block_verified_image(self):
        self.with_photo()
        with patch("src.producer.music", side_effect=OSError("fixture render failed")), \
             patch("src.verified_product_media.produce", side_effect=self.fake_produce):
            result = run(self.feed, self.proofs, self.output, self.checkout,
                         now=NOW.replace(hour=12), stage_media=lambda *args: "STAGED")
        self.assertEqual(result["images_staged"], 1)
        self.assertEqual(result["render_failures"], 1)

    def test_locked_video_format_falls_back_to_image(self):
        self.with_photo()
        from src.verified_product_media import _key
        lock = self.checkout / "content-locks" / (_key(self.proof, "video") + ".json")
        lock.parent.mkdir()
        lock.write_text("{}")
        with patch("src.verified_product_media.produce", side_effect=self.fake_produce):
            result = run(self.feed, self.proofs, self.output, self.checkout,
                         now=NOW.replace(hour=12), stage_media=lambda *args: "STAGED")
        self.assertEqual(result["images_staged"], 1)
        self.assertEqual(result["videos_staged"], 0)

    def test_scripted_purchase_check_is_distinct_and_deduplicated(self):
        self.with_photo()
        from src.verified_product_media import _key
        locks = self.checkout / "content-locks"
        locks.mkdir()
        (locks / (_key(self.proof, "video") + ".json")).write_text("{}")
        seen = []
        def produce_video(manifest, output):
            brief = json.loads(Path(manifest).read_text())
            if brief.get("video_concept") is None:
                return {}
            self.assertEqual(brief["video_concept"], "product_showcase")
            video = Path(output) / "scripted.mp4"
            video.write_bytes(b"distinct scripted video fixture")
            return {"video": video.name, "video_sha256": hashlib.sha256(video.read_bytes()).hexdigest(),
                    "technical_qa": {"status": "TECHNICAL_PASS"}, "product_photo_scenes": 4, "product_photo_sha256": self.proof["photo_sha256"]}
        def stage_video(path, receipt, checkout):
            data = json.loads(Path(receipt).read_text())
            seen.append(data)
            (locks / (data["content_key"] + ".json")).write_text("{}")
            return "STAGED"
        with patch("src.verified_product_media.produce", side_effect=produce_video), \
             patch("src.producer.music", side_effect=lambda p,*a: Path(p).write_bytes(b"audio")):
            first = run(self.feed, self.proofs, self.output, self.checkout, now=NOW,
                        scripted=True, stage_media=stage_video)
            self.assertEqual(first["videos_staged"], 1)
            self.assertIn("Kaufcheck", seen[0]["caption"])
            self.assertIn("&offer="+seen[0]["offer_id"]+"#angebote", seen[0]["caption"])
            self.assertNotEqual(seen[0]["content_key"], _key(self.proof, "video"))
            second = run(self.feed, self.proofs, self.output, self.checkout, now=NOW,
                         scripted=True, stage_media=stage_video)
            self.assertEqual(second["videos_staged"], 0)
            self.assertEqual(len(seen), 1)

    def test_typography_product_never_stages_video(self):
        with patch("src.producer.music") as music, \
             patch("src.verified_product_media.produce", side_effect=self.fake_produce):
            result = run(self.feed, self.proofs, self.output, self.checkout,
                         now=NOW, scripted=True, stage_media=lambda *args: "STAGED")
        music.assert_not_called()
        self.assertEqual(result["videos_staged"], 0)
        self.assertEqual(result["images_staged"], 1)

    def test_dual_production_uses_main_then_distinct_secondary_variant(self):
        from src.verified_product_media import run_dual
        from src.buffer_worker import delivery_marker
        self.with_photo()
        receipts = []
        concepts = []
        def fake_video(manifest, output):
            brief = json.loads(Path(manifest).read_text())
            concepts.append(brief["video_concept"])
            video = Path(output) / "video.mp4"
            video.write_bytes(brief["video_concept"].encode())
            return {"video": video.name, "video_sha256": hashlib.sha256(video.read_bytes()).hexdigest(),
                    "technical_qa": {"status": "TECHNICAL_PASS"}, "product_photo_scenes": 4,
                    "product_photo_sha256": self.proof["photo_sha256"]}
        def staged(media, receipt, checkout):
            data=json.loads(Path(receipt).read_text())
            receipts.append(data)
            ready=Path(checkout)/"ready"
            ready.mkdir(exist_ok=True)
            (ready/"receipt.json").write_text(json.dumps(data))
            lock=delivery_marker(checkout,data["sha256"],data["channel_handle"])
            lock.parent.mkdir(exist_ok=True)
            lock.write_text(json.dumps({"sha256":data["sha256"],"status":"SCHEDULED"}))
            content=Path(checkout)/"content-locks"
            content.mkdir(exist_ok=True)
            (content/(data["content_key"]+".json")).write_text("{}")
            return "STAGED"
        with patch("src.verified_product_media.produce",side_effect=fake_video), patch("src.producer.music",side_effect=lambda p,*a:Path(p).write_bytes(b"audio-fixture")):
            first=run_dual(self.feed,self.proofs,self.output,self.checkout,now=NOW,scripted=True,stage_media=staged)
            second=run_dual(self.feed,self.proofs,self.output,self.checkout,now=NOW,scripted=True,stage_media=staged)
        self.assertEqual(first["channel_handle"],"erco227")
        self.assertEqual(second["channel_handle"],"dy3ko4nveu0o")
        self.assertEqual(receipts[0]["offer_id"],receipts[1]["offer_id"])
        self.assertNotEqual(receipts[0]["sha256"],receipts[1]["sha256"])
        self.assertNotEqual(receipts[0]["content_key"],receipts[1]["content_key"])
        self.assertIn("src=erco227",receipts[0]["caption"])
        self.assertIn("src=dy3ko4nveu0o",receipts[1]["caption"])
        self.assertEqual(concepts,["product_showcase_main","product_showcase"])
