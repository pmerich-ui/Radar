from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
from src import growth_handoff as guide


class Continuity(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.now = datetime.now(timezone.utc)
        self.media = self.root / "media-result.json"

    def test_unique_and_exhaustible(self):
        self.assertEqual(len(set(map(guide.key, guide.LESSONS))),len(guide.LESSONS))
        folder = self.root/"content-locks"
        folder.mkdir()
        for item in guide.LESSONS:
            self.assertEqual(guide.choose(self.root,self.now),item)
            (folder/(guide.key(item)+".json")).write_text(json.dumps({"sha256":"a"*64}))
        self.assertIsNone(guide.choose(self.root,self.now))

    def test_recent_claim_prevents_second_lesson(self):
        (self.root/"state").mkdir()
        (self.root/"content-locks").mkdir()
        (self.root/"content-locks"/(guide.key(guide.LESSONS[0])+".json")).write_text(
            json.dumps({"sha256":"a"*64}))
        (self.root/"state/buffer-publication-budget.json").write_text(json.dumps(
            {"version":1,"claims":[{"at":self.now.isoformat(),"sha256":"a"*64}]}))
        self.assertIsNone(guide.choose(self.root,self.now+timedelta(hours=23)))
        self.assertEqual(guide.choose(self.root,self.now+timedelta(hours=24)),guide.LESSONS[1])

    def test_no_race_on_unconfirmed_upload(self):
        (self.root/"ready").mkdir()
        (self.root/"ready/receipt.json").write_text(json.dumps({"sha256":"a"*64}))
        with patch.object(guide,"render") as renderer:
            self.assertEqual(guide.run(self.root),"WAITING_FOR_DELIVERY")
            renderer.assert_not_called()

    def test_product_first(self):
        with patch.object(guide,"run",return_value="STAGED") as run:
            for status in ["STAGED","WAITING_FOR_DELIVERY","ALREADY_STAGED","ERROR"]:
                self.media.write_text(json.dumps({"status":status}))
                self.assertEqual(guide.fallback(self.root,self.root),"PRODUCT_SLOT_RESERVED")
            run.assert_not_called()
            self.media.write_text(json.dumps({"status":"NO_NEW_VERIFIED_VIDEO"}))
            self.assertEqual(guide.fallback(self.root,self.root),"AFFILIATE_RESEARCH_PRIORITY")
            run.assert_not_called()
            (self.root/"state").mkdir()
            (self.root/"state/hourly-health.json").write_text(json.dumps({"history":[
                {"delivery":"SCHEDULED","affiliate_offer_scheduled":format(i,"024x")} for i in range(4)]}))
            self.assertEqual(guide.fallback(self.root,self.root),"STAGED")
            run.assert_called_once()

    def test_workflow(self):
        text=Path(".github/workflows/agent-task-queue.yml").read_text()
        self.assertEqual(text.count("python -m src.buffer_worker "),1)
        self.assertEqual(text.count("cron:"),1)
        self.assertIn("github.event.workflow_run.event == 'schedule'",text)
        self.assertIn("github.event.workflow_run.head_repository.full_name == github.repository",text)
        self.assertIn("elapsed.total_seconds() >= 5400",text)
        self.assertLess(text.index("python -m src.verified_product_media"),text.index("from src.growth_handoff"))
