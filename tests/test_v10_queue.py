import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from src.v10_queue import connect, enqueue, claim, complete, recover, import_snapshot


class QueueTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = connect(self.root / "queue.sqlite")
        self.addCleanup(self.db.close)
        self.job = "v10-product-render-test"

    def test_duplicate_claim_and_restart(self):
        self.assertTrue(enqueue(self.db, self.job))
        self.assertFalse(enqueue(self.db, self.job))
        self.assertTrue(claim(self.db, self.job, "worker"))
        self.assertFalse(claim(self.db, self.job, "other"))
        reopened = connect(self.root / "queue.sqlite")
        self.addCleanup(reopened.close)
        self.assertFalse(claim(reopened, self.job, "other"))
        file = self.root / "evidence.json"
        file.write_text("{}")
        with self.assertRaisesRegex(ValueError, "MATCHING_STRUCTURED_EVIDENCE_REQUIRED"):
            complete(reopened, self.job, "worker", file)
        artifact = self.root / "fixture.txt"
        artifact.write_text("test")
        file.write_text(json.dumps({"job_id": self.job, "status": "COMPLETED", "evidence": {"artifact_file":artifact.name,"artifact_sha256":hashlib.sha256(artifact.read_bytes()).hexdigest()}}))
        self.assertFalse(complete(reopened, self.job, "other", file))
        self.assertTrue(complete(reopened, self.job, "worker", file))
        self.assertFalse(complete(reopened, self.job, "worker", file))

    def test_recovery_only_local_with_retry_cap(self):
        enqueue(self.db, self.job)
        for attempt in range(3):
            self.assertTrue(claim(self.db, self.job, "worker"))
            with self.db:
                self.db.execute("UPDATE v10_production_jobs SET lease_until='2000-01-01' WHERE id=?", (self.job,))
                self.db.execute("INSERT OR IGNORE INTO v10_production_jobs(id,status,lease_until) VALUES ('v10-publisher-test','running','2000-01-01')")
            self.assertEqual(recover(self.db), 1)
        self.assertEqual(self.db.execute("SELECT status FROM v10_production_jobs WHERE id=?", (self.job,)).fetchone()[0], "failed")
        self.assertEqual(self.db.execute("SELECT status FROM v10_production_jobs WHERE id='v10-publisher-test'").fetchone()[0], "running")

    def test_import_rejects_overwrite(self):
        path = self.root / "snapshot.json"
        path.write_text(json.dumps({"tables":[{"name":"v10_production_jobs","rows":[{"id":"test", "status":"done","created_at":"2026-12-07 00:00:00","lease_until":None,"attempts":0,"owner":None}]}]}))
        self.assertEqual(import_snapshot(self.db, path), 1)
        with self.assertRaisesRegex(ValueError, "DESTINATION_NOT_EMPTY"):
            import_snapshot(self.db, path)
