import hashlib
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from src.buffer_worker import active_claims, persist, run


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
        with patch("src.buffer_worker.configure_destination") as dest, \\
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

    def test_duplicate_claim_rejected(self):
        self.budget(1)
        path = self.root / "state/buffer-publication-budget.json"
        state = json.loads(path.read_text())
        state["claims"].append(dict(state["claims"][0]))
        path.write_text(json.dumps(state))
        with self.assertRaisesRegex(ValueError, "DUPLICATE_PUBLICATION_CLAIM"):
            active_claims(self.root)
