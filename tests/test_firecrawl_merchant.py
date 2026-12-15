import io
from urllib.error import HTTPError, URLError
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from src.firecrawl_merchant import FirecrawlFallback

URL = "https://shop.example/product/456"
NOW = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc)


class _Response:
    status = 200
    def __init__(self, body):
        self.body = json.dumps(body).encode()
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, size):
        return self.body


class FirecrawlMerchantTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.events = []
        self.network = []
        self.data = {"success": True, "data": {
            "html": "<html><script type='application/ld+json'>{}</script></html>",
            "metadata": {"url": URL, "statusCode": 200}}}
        def opener(req, timeout):
            self.events.append("network")
            self.network.append(req)
            return _Response(self.data)
        self.opener = opener
        def git(root, *args):
            self.events.append("git:" + args[0])
        self.git = git
        self.dns = patch("src.firecrawl_merchant.socket.getaddrinfo",
                         return_value=[(0,0,0,"",("8.8.8.8",443))])
        self.dns.start()
        self.addCleanup(self.dns.stop)

    def provider(self, **kw):
        return FirecrawlFallback(self.root, limit=1, token="fixture-secret",
                                 opener=self.opener, git=self.git, now=NOW, **kw)

    def test_undefined_opt_in_does_not_contact_provider(self):
        service = FirecrawlFallback(self.root, limit=0, token="fixture-secret",
                                    opener=self.opener, git=self.git, now=NOW)
        self.assertFalse(service.enabled())
        with self.assertRaisesRegex(ValueError, "FIRECRAWL_DISABLED"):
            service(URL, {"shop.example"}, lambda url: True)
        self.assertEqual(self.events, [])

    def test_claim_is_durable_before_provider_network_request(self):
        service = self.provider()
        html = service(URL, {"shop.example"}, lambda url: True)
        self.assertIn("<html>", html)
        self.assertEqual(self.events, ["git:add", "git:-c", "git:push", "network"])
        ledger = json.loads((self.root/"state/firecrawl-usage.json").read_text())
        self.assertEqual(len(ledger["claimed_hashes"]), 1)
        self.assertNotIn("shop.example", (self.root/"state/firecrawl-usage.json").read_text())
        self.assertNotIn("fixture-secret", (self.root/"state/firecrawl-usage.json").read_text())
        self.assertEqual(self.network[0].full_url, "https://api.firecrawl.dev/v2/scrape")
        self.assertIn('"formats": ["html"]', self.network[0].data.decode())

    def test_second_attempt_cannot_consume_extra_credit(self):
        service = self.provider()
        service(URL, {"shop.example"}, lambda url: True)
        with self.assertRaisesRegex(ValueError, "FIRECRAWL_DAILY_QUOTA_EXHAUSTED"):
            service(URL, {"shop.example"}, lambda url: True)
        self.assertEqual(len(self.network), 1)

    def test_foreign_redirect_is_rejected(self):
        self.data["data"]["metadata"]["url"] = "https://evil.example/product/456"
        with self.assertRaisesRegex(ValueError, "FIRECRAWL_FINAL_URL_MISMATCH"):
            self.provider()(URL, {"shop.example"}, lambda url: True)

    def test_private_ip_is_rejected_before_claim(self):
        with patch("src.firecrawl_merchant.socket.getaddrinfo",
                   return_value=[(0,0,0,"",("127.0.0.1",443))]):
            with self.assertRaisesRegex(ValueError, "FIRECRAWL_NON_PUBLIC_HOST"):
                self.provider()(URL, {"shop.example"}, lambda url: True)
        self.assertEqual(self.events, [])

    def test_query_string_never_sent_to_external_service(self):
        with self.assertRaisesRegex(ValueError, "FIRECRAWL_URL_NOT_ALLOWED"):
            self.provider()(URL+"?token=secret", {"shop.example"}, lambda url: True)
        self.assertEqual(self.events, [])

    def test_robots_denial_never_claims_credit(self):
        with self.assertRaisesRegex(ValueError, "FIRECRAWL_URL_NOT_ALLOWED"):
            self.provider()(URL, {"shop.example"}, lambda url: False)
        self.assertEqual(self.events, [])

    def test_failed_provider_still_counts_against_quota(self):
        def offline(req, timeout):
            self.events.append("network")
            raise OSError("offline")
        provider = FirecrawlFallback(self.root, limit=1, token="secret", opener=offline,
                                     git=self.git, now=NOW)
        with self.assertRaisesRegex(ValueError, "FIRECRAWL_TRANSPORT_FAILED"):
            provider(URL, {"shop.example"}, lambda url: True)
        self.assertEqual(len(self.events), 4)
        with self.assertRaisesRegex(ValueError, "FIRECRAWL_DAILY_QUOTA_EXHAUSTED"):
            provider(URL, {"shop.example"}, lambda url: True)

    def test_http_errors_are_classified_without_logging_sensitive_response(self):
        from io import BytesIO
        for status, code in ((401, "FIRECRAWL_AUTHORIZATION_FAILED"),
                             (403, "FIRECRAWL_AUTHORIZATION_FAILED"),
                             (402, "FIRECRAWL_PROVIDER_CREDITS_EXHAUSTED"),
                             (429, "FIRECRAWL_PROVIDER_RATE_LIMITED"),
                             (503, "FIRECRAWL_PROVIDER_SERVER_ERROR"),
                             (400, "FIRECRAWL_PROVIDER_HTTP_ERROR")):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as tmp:
                def reject(req, timeout):
                    raise HTTPError(req.full_url, status, "private body", {},
                                    BytesIO(b"secret provider details"))
                service = FirecrawlFallback(tmp, limit=1, token="secret",
                                             opener=reject, git=self.git, now=NOW)
                with self.assertRaisesRegex(ValueError, "^" + code + "$"):
                    service(URL, {"shop.example"}, lambda url: True)

    def test_malformed_provider_response_is_classified(self):
        with tempfile.TemporaryDirectory() as tmp:
            class BadResponse(_Response):
                def read(self, size):
                    return b"{not json"
            service = FirecrawlFallback(tmp, limit=1, token="secret",
                                         opener=lambda req, timeout: BadResponse({}),
                                         git=self.git, now=NOW)
            with self.assertRaisesRegex(ValueError, "^FIRECRAWL_MALFORMED_RESPONSE$"):
                service(URL, {"shop.example"}, lambda url: True)
