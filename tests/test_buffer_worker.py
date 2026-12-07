import hashlib
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path
import unittest
from unittest.mock import patch
from src.buffer_worker import run


class WorkerTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.env=patch.dict("os.environ",{"BUFFER_API_KEY":"fixture","BUFFER_ORGANIZATION_ID":"org","BUFFER_CHANNEL_ID":"channel"})
        self.env.start();self.addCleanup(self.env.stop)
        destination=patch("src.buffer_worker.configure_destination")
        destination.start();self.addCleanup(destination.stop)

    def ready(self):
        (self.root/"ready").mkdir()
        (self.root/"ready/video.mp4").write_bytes(b"fixture")
        digest=hashlib.sha256(b"fixture").hexdigest()
        (self.root/"ready/receipt.json").write_text(json.dumps({"sha256":digest,"approved_at":datetime.now(timezone.utc).isoformat(),"channel_handle":"dy3ko4nveu0o"}))
        return digest

    def test_no_media_does_not_publish(self):
        with patch("src.buffer_worker.deliver") as delivery:
            self.assertEqual(run(self.root),"NO_APPROVED_MEDIA")
            delivery.assert_not_called()

    def test_existing_lock_never_repeats(self):
        digest=self.ready();(self.root/"delivery-locks").mkdir()
        (self.root/"delivery-locks"/(digest+".json")).write_text("{}")
        with patch("src.buffer_worker.deliver") as delivery:
            self.assertEqual(run(self.root),"EXISTING_DELIVERY_LOCK_RECONCILE_ONLY")
            delivery.assert_not_called()

    def test_lock_push_failure_stops_delivery(self):
        self.ready()
        with patch("src.buffer_worker.persist",side_effect=RuntimeError("push refused")),patch("src.buffer_worker.deliver") as delivery:
            with self.assertRaises(RuntimeError):run(self.root)
            delivery.assert_not_called()

    def test_confirmed_schedule_after_claim(self):
        self.ready();events=[]
        with patch("src.buffer_worker.persist",side_effect=lambda *a:events.append(a[2])),patch("src.buffer_worker.deliver",side_effect=lambda *a:events.append("API") or {"status":"SCHEDULED"}):
            self.assertEqual(run(self.root),"SCHEDULED")
        self.assertEqual(events,["CLAIMED","API","SCHEDULED"])
