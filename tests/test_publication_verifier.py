import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.publication_verifier import audit, provider_ids


class PublicationVerifierTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "delivery-locks").mkdir()

    def lock(self, digest, status, post_id=None):
        path = self.root / "delivery-locks" / (digest * 64 + ".json")
        path.write_text(json.dumps({"sha256": digest * 64, "status": status, "post_id": post_id}))
        return path

    @staticmethod
    def provider(query):
        status = "sent" if "status: [sent]" in query else "error"
        ids = ["post-sent"] if status == "sent" else ["post-error"]
        return {"posts": {"edges": [{"node": {"id": i, "status": status}} for i in ids],
                          "pageInfo": {"hasNextPage": False}}}

    def test_empty_does_not_contact_buffer(self):
        self.assertEqual(audit(self.root)["status"], "NO_SCHEDULED_POSTS")

    def test_claimed_never_counted_as_sent(self):
        self.lock("a", "CLAIMED", "post-sent")
        self.assertEqual(audit(self.root)["claims"], 0)

    def test_sent_not_public_tiktok_confirmation(self):
        self.lock("a", "SCHEDULED", "post-sent")
        self.lock("b", "SCHEDULED", "post-error")
        self.lock("c", "SCHEDULED", "post-unknown")
        result = audit(self.root, call=self.provider, destination=("org", "channel"))
        self.assertEqual(result["buffer_sent"], 1)
        self.assertEqual(result["buffer_error"], 1)
        self.assertEqual(result["buffer_not_confirmed"], 1)
        self.assertEqual(result["public_tiktok_urls_verified"], 0)

    def test_missing_token_fails_closed(self):
        self.lock("a", "SCHEDULED", "post-sent")
        with patch.dict("os.environ", {"BUFFER_API_KEY": ""}):
            self.assertEqual(audit(self.root)["status"], "BUFFER_CONFIGURATION_MISSING")

    def test_truncated_provider_history_fails_closed(self):
        self.lock("a", "SCHEDULED", "post-sent")
        def truncated(query):
            data = self.provider(query)
            data["posts"]["pageInfo"]["hasNextPage"] = True
            return data
        self.assertEqual(audit(self.root, call=truncated, destination=("org", "channel"))["status"],
                         "PROVIDER_HISTORY_UNVERIFIED")

    def test_invalid_lock_rejected(self):
        self.lock("a", "SCHEDULED", None)
        with self.assertRaisesRegex(ValueError, "MISSING_POST_ID"):
            audit(self.root)

    def test_provider_query_scopes_channel(self):
        queries = []
        def capture(q):
            queries.append(q)
            return self.provider(q)
        provider_ids(capture, "exact-org", "exact-channel", "sent")
        self.assertIn('organizationId: "exact-org"', queries[0])
        self.assertIn('channelIds: ["exact-channel"]', queries[0])
