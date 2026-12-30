import hashlib
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from src.buffer_worker import active_claims, persist, run, publication_slot_id


class PublicationBudgetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        env = patch.dict("os.environ", {"BUFFER_API_KEY": "fixture"})
        env.start()
        self.addCleanup(env.stop)
        incident = patch("src.buffer_worker.KNOWN_COOLDOWN_UNTIL",
                         datetime(2000, 1, 1, tzinfo=timezone.utc))
        incident.start()
        self.addCleanup(incident.stop)

    def ready(self):
        ready = self.root / "ready"
        ready.mkdir()
        (ready / "video.mp4").write_bytes(b"fixture")
        digest = hashlib.sha256(b"fixture").hexdigest()
        (ready / "receipt.json").write_text(json.dumps({
            "sha256": digest, "channel_handle": "dy3ko4nveu0o",
            "approved_at": datetime.now(timezone.utc).isoformat()}))
        return digest

    def budget(self, n, *, ago=timedelta(minutes=5)):
        path = self.root / "state/buffer-publication-budget.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        at = (datetime.now(timezone.utc) - ago).isoformat()
        path.write_text(json.dumps({"version": 1, "claims": [
            {"sha256": format(i, "064x"), "at": at} for i in range(n)]}))
        return path

    def test_claim_commits_atomically_with_budget(self):
        digest = "a" * 64
        marker = self.root / "delivery-locks" / (digest + ".json")
        calls = []
        with patch("src.buffer_worker.git", side_effect=lambda root, *args: calls.append(args)):
            persist(self.root, marker, "CLAIMED", digest)
        state = json.loads((self.root / "state/buffer-publication-budget.json").read_text())
        self.assertEqual(state["claims"][0]["sha256"], digest)
        self.assertTrue(any("state/buffer-publication-budget.json" in a for a in calls))
        self.assertTrue(marker.is_file())

    def test_sixth_attempt_blocks_before_any_provider_call(self):
        self.ready()
        self.budget(5)
        with patch("src.buffer_worker.configure_destination") as dest, \
             patch("src.buffer_worker.deliver") as publish:
            self.assertEqual(run(self.root), "PUBLICATION_ROLLING_LIMIT")
            dest.assert_not_called()
            publish.assert_not_called()

    def test_old_entries_expire_without_blocking(self):
        self.budget(5, ago=timedelta(hours=25))
        self.assertEqual(active_claims(self.root), [])

    def test_corrupted_budget_blocks_new_publish(self):
        self.ready()
        path = self.budget(1)
        path.write_text('{"version":1,"claims":"bad"}')
        with patch("src.buffer_worker.configure_destination") as dest:
            self.assertEqual(run(self.root), "BUDGET_STATE_UNVERIFIED")
            dest.assert_not_called()

    def test_primary_and_secondary_swiss_slots_follow_cet_and_cest(self):
        winter_primary = datetime(2026, 12, 31, 7, 17, tzinfo=timezone.utc)
        winter_secondary = datetime(2026, 12, 31, 9, 17, tzinfo=timezone.utc)
        summer_primary = datetime(2026, 7, 1, 6, 17, tzinfo=timezone.utc)
        self.assertEqual(publication_slot_id("erco227", winter_primary),
                         "erco227:2026-12-31:08:00")
        self.assertEqual(publication_slot_id("dy3ko4nveu0o", winter_secondary),
                         "dy3ko4nveu0o:2026-12-31:10:00")
        self.assertEqual(publication_slot_id("erco227", summer_primary),
                         "erco227:2026-07-01:08:00")
        self.assertIsNone(publication_slot_id("erco227",
                         datetime(2026, 12, 31, 8, 17, tzinfo=timezone.utc)))

    def test_only_one_publication_claim_per_channel_slot(self):
        digest = "a" * 64
        marker = self.root / "delivery-locks" / (digest + ".json")
        slot = "dy3ko4nveu0o:2026-12-31:10:00"
        with patch("src.buffer_worker.git"):
            persist(self.root, marker, "CLAIMED", digest, target="dy3ko4nveu0o", slot_id=slot)
        claims = active_claims(self.root)
        self.assertEqual(claims[0]["channel_handle"], "dy3ko4nveu0o")
        self.assertEqual(claims[0]["slot_id"], slot)

    def test_scheduled_run_cannot_reuse_a_slot(self):
        self.ready()
        other = "a" * 64
        marker = self.root / "delivery-locks" / (other + ".json")
        slot = "dy3ko4nveu0o:2026-12-31:10:00"
        with patch("src.buffer_worker.git"):
            persist(self.root, marker, "CLAIMED", other, target="dy3ko4nveu0o", slot_id=slot)
        with patch.dict("os.environ", {"GITHUB_EVENT_NAME":"schedule"}), \\
             patch("src.buffer_worker.publication_slot_id", return_value=slot), \\
             patch("src.buffer_worker.configure_destination") as destination, \\
             patch("src.buffer_worker.deliver") as publish:
            self.assertEqual(run(self.root), "PUBLISHING_SLOT_ALREADY_USED")
            destination.assert_not_called()
            publish.assert_not_called()

    def test_scheduled_run_outside_configured_slot_is_skipped(self):
        self.ready()
        with patch.dict("os.environ", {"GITHUB_EVENT_NAME":"schedule"}), \\
             patch("src.buffer_worker.publication_slot_id", return_value=None), \\
             patch("src.buffer_worker.configure_destination") as destination, \\
             patch("src.buffer_worker.deliver") as publish:
            self.assertEqual(run(self.root), "OUTSIDE_PUBLISHING_SLOT")
            destination.assert_not_called()
            publish.assert_not_called()

    def test_duplicate_claim_rejected(self):
        self.budget(1)
        path = self.root / "state/buffer-publication-budget.json"
        state = json.loads(path.read_text())
        state["claims"].append(dict(state["claims"][0]))
        path.write_text(json.dumps(state))
        with self.assertRaisesRegex(ValueError, "DUPLICATE_PUBLICATION_CLAIM"):
            active_claims(self.root)
