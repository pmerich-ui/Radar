import json
import tempfile
import unittest
from pathlib import Path
from src.publication_verifier import audit, check_public_tiktok_url, provider_posts

VIDEO = "https://www.tiktok.com/@dy3ko4nveu0o/video/7717300401279601953?utm_source=buffer"


class _Response:
    status = 200
    headers = {"Content-Type": "text/html; charset=utf-8"}
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, n):
        return b'<html><body>dy3ko4nveu0o 7717300401279601953</body></html>'


class TikTokUrlTests(unittest.TestCase):
    def test_valid_page_requires_own_handle_and_id(self):
        requested = []
        def opener(req, timeout):
            requested.append(req.full_url)
            return _Response()
        self.assertTrue(check_public_tiktok_url(VIDEO, opener=opener))
        self.assertEqual(requested, ["https://www.tiktok.com/@dy3ko4nveu0o/video/7717300401279601953"])

    def test_other_accounts_rejected_without_request(self):
        self.assertFalse(check_public_tiktok_url("https://www.tiktok.com/@erco227/video/7717300401279601953",
                                                opener=lambda *x, **y: (_ for _ in ()).throw(AssertionError())))

    def test_non_https_and_foreign_host_rejected(self):
        self.assertFalse(check_public_tiktok_url(VIDEO.replace("https:", "http:")))
        self.assertFalse(check_public_tiktok_url("https://www.tiktok.com.evil.example/@dy3ko4nveu0o/video/7717300401279601953"))

    def test_provider_pagination_collects_all_pages(self):
        queries = []
        def pages(q):
            queries.append(q)
            if len(queries) == 1:
                return {"posts": {"edges": [{"node": {"id": "older", "status": "sent",
                                                       "externalLink": VIDEO}}],
                                   "pageInfo": {"hasNextPage": True, "endCursor": "next"}}}
            return {"posts": {"edges": [{"node": {"id": "newer", "status": "sent",
                                                   "externalLink": VIDEO}}],
                               "pageInfo": {"hasNextPage": False}}}
        result = provider_posts(pages, "org", "channel", "sent")
        self.assertEqual(set(result), {"older", "newer"})
        self.assertIn('after: "next"', queries[1])

    def test_audit_only_count_independent_verified_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            locks = root / "delivery-locks"
            locks.mkdir()
            digest = "a" * 64
            (locks / (digest + ".json")).write_text(json.dumps({
                "sha256": digest, "status": "SCHEDULED", "post_id": "post-fixture"}))
            def provider(query):
                sent = "status: [sent]" in query
                return {"posts": {"edges": [{"node": {
                    "id": "post-fixture", "status": "sent", "externalLink": VIDEO}}] if sent else [],
                    "pageInfo": {"hasNextPage": False}}}
            confirmed = audit(root, call=provider, destination=("org", "channel"), link_checker=lambda url: url == VIDEO)
            self.assertEqual(confirmed["public_tiktok_urls_verified"], 1)
            self.assertEqual(confirmed["verified_urls"], [VIDEO])
            failed = audit(root, call=provider, destination=("org", "channel"), link_checker=lambda url: False)
            self.assertEqual(failed["public_tiktok_urls_verified"], 0)
