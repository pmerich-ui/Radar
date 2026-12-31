import hashlib
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path
import unittest
from unittest.mock import patch
from src.buffer_worker import run, persist


class WorkerTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.env=patch.dict("os.environ",{"BUFFER_API_KEY":"fixture","BUFFER_ORGANIZATION_ID":"org","BUFFER_CHANNEL_ID":"channel"})
        self.env.start();self.addCleanup(self.env.stop)
        destination=patch("src.buffer_worker.configure_destination")
        destination.start();self.addCleanup(destination.stop)
        incident=patch("src.buffer_worker.KNOWN_COOLDOWN_UNTIL",datetime(2000,1,1,tzinfo=timezone.utc))
        incident.start();self.addCleanup(incident.stop)
        history=patch("src.buffer_worker.reconcile_cooldown",return_value=False)
        self.history=history.start();self.addCleanup(history.stop)

    def ready(self):
        (self.root/"ready").mkdir()
        (self.root/"ready/video.mp4").write_bytes(b"fixture")
        digest=hashlib.sha256(b"fixture").hexdigest()
        (self.root/"ready/receipt.json").write_text(json.dumps({"sha256":digest,"approved_at":datetime.now(timezone.utc).isoformat(),"channel_handle":"dy3ko4nveu0o"}))
        return digest

    def test_durable_receipt_retains_only_public_delivery_identifiers(self):
        marker = self.root / "delivery-locks" / "fixture.json"
        with patch("src.buffer_worker.git"):
            persist(self.root, marker, "SCHEDULED", "digest", {
                "post_id": "post-fixture", "asset_id": "asset-fixture",
                "due_at": "2026-12-09T12:00:00Z", "token": "never-store"})
        self.assertEqual(json.loads(marker.read_text()), {
            "sha256": "digest", "status": "SCHEDULED",
            "post_id": "post-fixture", "asset_id": "asset-fixture",
            "due_at": "2026-12-09T12:00:00Z"})

    def test_no_media_does_not_publish(self):
        with patch("src.buffer_worker.deliver") as delivery:
            self.assertEqual(run(self.root),"NO_APPROVED_MEDIA")
            delivery.assert_not_called()

    def test_existing_lock_never_repeats(self):
        digest=self.ready();(self.root/"delivery-locks").mkdir()
        (self.root/"delivery-locks"/(digest+".json")).write_text(json.dumps({"status":"CLAIMED"}))
        with patch("src.buffer_worker.deliver") as delivery:
            self.assertEqual(run(self.root),"RECONCILIATION_REQUIRED")
            delivery.assert_not_called()

    def test_expired_locked_media_never_republishes(self):
        digest=self.ready()
        receipt=self.root/"ready/receipt.json"
        data=json.loads(receipt.read_text())
        data["approved_at"]="2000-01-01T00:00:00+00:00"
        receipt.write_text(json.dumps(data))
        (self.root/"delivery-locks").mkdir()
        (self.root/"delivery-locks"/(digest+".json")).write_text(json.dumps({"status":"CLAIMED"}))
        with patch("src.buffer_worker.deliver") as delivery:
            self.assertEqual(run(self.root),"RECONCILIATION_REQUIRED")
            delivery.assert_not_called()

    def test_lock_push_failure_stops_delivery(self):
        self.ready()
        with patch("src.buffer_worker.persist",side_effect=RuntimeError("push refused")),patch("src.buffer_worker.deliver") as delivery:
            with self.assertRaises(RuntimeError):run(self.root)
            delivery.assert_not_called()

    def test_history_failure_blocks_delivery(self):
        self.ready()
        self.history.side_effect=RuntimeError("unavailable")
        with patch("src.buffer_worker.deliver") as delivery:
            self.assertEqual(run(self.root),"PROVIDER_HISTORY_UNVERIFIED")
            delivery.assert_not_called()

    def test_history_limit_blocks_delivery(self):
        self.ready()
        self.history.return_value=True
        with patch("src.buffer_worker.deliver") as delivery:
            self.assertEqual(run(self.root),"TIKTOK_PROVIDER_COOLDOWN")
            delivery.assert_not_called()

    def test_same_digest_already_claimed_on_other_account(self):
        digest=self.ready()
        (self.root/"delivery-locks").mkdir()
        (self.root/"delivery-locks"/(digest+".erco227.json")).write_text(json.dumps({"status":"SCHEDULED"}))
        with patch("src.buffer_worker.deliver") as delivery:
            self.assertEqual(run(self.root),"EXISTING_DELIVERY_LOCK_RECONCILE_ONLY")
            delivery.assert_not_called()

    def test_erco_receipt_uses_only_erco_marker(self):
        digest=self.ready()
        p=self.root/"ready/receipt.json"
        evidence=json.loads(p.read_text())
        evidence["channel_handle"]="erco227"
        p.write_text(json.dumps(evidence))
        with patch("src.buffer_worker.persist") as persist_mock, patch("src.buffer_worker.deliver",return_value={"status":"SCHEDULED"}), patch("src.buffer_worker.configure_destination") as destination:
            self.assertEqual(run(self.root),"SCHEDULED")
            destination.assert_called_once_with(target="erco227")
            self.assertEqual(persist_mock.call_args_list[0].args[1].name,digest+".erco227.json")

    def test_confirmed_schedule_after_claim(self):
        self.ready();events=[]
        with patch("src.buffer_worker.persist",side_effect=lambda *a, **kw:events.append(a[2])),patch("src.buffer_worker.deliver",side_effect=lambda *a:events.append("API") or {"status":"SCHEDULED"}):
            self.assertEqual(run(self.root),"SCHEDULED")
        self.assertEqual(events,["CLAIMED","API","SCHEDULED"])


class DestinationTest(unittest.TestCase):
    def test_documented_channel_query(self):
        from src.buffer_worker import configure_destination
        from src import buffer_delivery
        def mock(query, variables=None):
            if 'account' in query:
                return {'account':{'organizations':[{'id':'6aeccbd04fd516ebbbb34ca0'}]}}
            self.assertIn('organizationId: "6aeccbd04fd516ebbbb34ca0"',query)
            self.assertNotIn('displayName',query)
            return {'channels':[{'id':'6b165be45ead0a865d40cec8','name':'dy3ko4nveu0o','service':'tiktok','isQueuePaused':False},{'id':'wrong','name':'erco227','service':'tiktok'}]}
        with patch('src.buffer_api.call',side_effect=mock),patch('src.buffer_delivery.ORG',''),patch('src.buffer_delivery.CHANNEL',''):
            configure_destination()
            self.assertEqual(buffer_delivery.CHANNEL,'6b165be45ead0a865d40cec8')

    def test_exact_erco_destination_and_never_guess_other_target(self):
        from src.buffer_worker import configure_destination, PRIMARY_TARGET, TARGET_CHANNELS
        from src import buffer_delivery
        def mock(query, variables=None):
            if "account" in query:
                return {"account": {"organizations": [{"id": "6aeccbd04fd516ebbbb34ca0"}]}}
            return {"channels": [
                {"id": "6aeccdabe29c69a17173a06c", "name": "erco227", "service": "tiktok"},
                {"id": "6b165be45ead0a865d40cec8", "name": "dy3ko4nveu0o", "service": "tiktok"}]}
        with patch("src.buffer_api.call", side_effect=mock), patch("src.buffer_delivery.ORG",""), patch("src.buffer_delivery.CHANNEL",""):
            configure_destination(PRIMARY_TARGET)
            self.assertEqual((buffer_delivery.ORG, buffer_delivery.CHANNEL), TARGET_CHANNELS[PRIMARY_TARGET])
            with self.assertRaisesRegex(ValueError,"EXACT_TARGET"):
                configure_destination("another-account")
