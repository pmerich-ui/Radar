"""Public TikTok publication evidence is durable, verified and idempotent."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from src.publication_evidence_store import persist_verified


URL = "https://www.tiktok.com/@dy3ko4nveu0o/video/7717300401279601953?utm_source=buffer"


class PublicationEvidenceStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.calls = []

    def git(self, root, *args):
        self.calls.append(args)
        if args == ("branch", "--show-current"):
            return SimpleNamespace(stdout="dealradar-media\n")
        if args == ("status", "--porcelain"):
            return SimpleNamespace(stdout="")
        return SimpleNamespace(stdout="")

    def result(self, url=URL, post_id="6b1bc1e51b2fd3a98abb1ae9"):
        return {"status": "BUFFER_PUBLIC_TIKTOK_CHECKED",
                "verified_posts": [{"url": url, "post_id": post_id}]}

    def test_verified_url_persisted_without_tracking(self):
        status = persist_verified(self.root, self.result(), git_call=self.git)
        self.assertEqual(status, "PUBLIC_URLS_PERSISTED")
        data = json.loads((self.root / "state/tiktok-publications.json").read_text())
        self.assertEqual(len(data["posts"]), 1)
        self.assertEqual(data["posts"]["6b1bc1e51b2fd3a98abb1ae9"]["url"],
                         URL.split("?")[0])
        self.assertTrue(any(x and x[0] == "push" for x in self.calls))

    def test_duplicate_never_creates_second_commit(self):
        persist_verified(self.root, self.result(), git_call=self.git)
        self.calls.clear()
        self.assertEqual(persist_verified(self.root, self.result(), git_call=self.git),
                         "ALREADY_RECORDED")
        self.assertFalse(any(x and x[0] == "push" for x in self.calls))

    def test_unverified_claim_does_not_persist(self):
        result = self.result()
        result["status"] = "PROVIDER_HISTORY_UNVERIFIED"
        self.assertEqual(persist_verified(self.root, result, git_call=self.git),
                         "AUDIT_NOT_VERIFIED")
        self.assertFalse((self.root / "state/tiktok-publications.json").exists())

    def test_foreign_tiktok_account_blocked(self):
        invalid = URL.replace("dy3ko4nveu0o", "erco227")
        with self.assertRaisesRegex(ValueError, "INVALID_TIKTOK_URL"):
            persist_verified(self.root, self.result(invalid), git_call=self.git)
        self.assertFalse((self.root / "state/tiktok-publications.json").exists())

    def test_conflicting_recheck_blocks(self):
        persist_verified(self.root, self.result(), git_call=self.git)
        with self.assertRaisesRegex(ValueError, "CONFLICTING_PUBLICATION_URL"):
            persist_verified(self.root,
                             self.result(URL.replace("7717300401279601953", "7717300401279601999")),
                             git_call=self.git)

    def test_only_existing_media_branch_can_be_written(self):
        def wrong_branch(root, *args):
            return SimpleNamespace(stdout="main\n" if args[0] == "branch" else "")
        with self.assertRaisesRegex(ValueError, "WRONG_MEDIA_BRANCH"):
            persist_verified(self.root, self.result(), git_call=wrong_branch)


if __name__ == "__main__":
    unittest.main()
