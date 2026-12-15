"""Optional Firecrawl browser-rendered merchant evidence, strictly quota gated.

Never sends Awin tokens, merchant affiliate URLs, query strings, customer data,
or private evidence manifests. Retains exact product/price/shipping validation
in merchant_evidence_builder; a scrape alone cannot approve an offer.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import socket
import subprocess
from urllib.parse import urlsplit
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener
from .awin_promotions import NoRedirect

ENDPOINT = "https://api.firecrawl.dev/v2/scrape"
MAX_RESPONSE = 8_000_000
MAX_CALLS_PER_DAY = 1


def validate_merchant(url, hosts, allowed_path):
    p = urlsplit(url)
    if (p.scheme != "https" or p.hostname not in hosts or p.username or p.password
            or p.port not in (None, 443) or p.query or p.fragment
            or not p.path.startswith("/") or not allowed_path(url)):
        raise ValueError("FIRECRAWL_URL_NOT_ALLOWED")
    addresses = socket.getaddrinfo(p.hostname, 443, type=socket.SOCK_STREAM)
    if not addresses or any(
        not ipaddress.ip_address(entry[4][0]).is_global for entry in addresses
    ):
        raise ValueError("FIRECRAWL_NON_PUBLIC_HOST")
    return p.hostname


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True,
                          capture_output=True, text=True, timeout=45)


class FirecrawlFallback:
    def __init__(self, media_checkout, *, limit=0, token=None, opener=None, git=_git, now=None):
        self.checkout = Path(media_checkout).resolve()
        self.token = token if token is not None else os.getenv("FIRECRAWL_API_KEY", "")
        self.limit = limit
        self.opener = opener if opener is not None else build_opener(NoRedirect()).open
        self.git = git
        self.now = now if now is not None else datetime.now(timezone.utc)
        if type(limit) is not int or not 0 <= limit <= MAX_CALLS_PER_DAY:
            raise ValueError("FIRECRAWL_QUOTA_INVALID")
        if self.now.tzinfo is None:
            raise ValueError("FIRECRAWL_CLOCK_INVALID")

    def enabled(self):
        return bool(self.token) and self.limit > 0

    def _claim(self, url):
        """Commit and push durable usage BEFORE sending any paid API request."""
        if not self.checkout.is_dir():
            raise ValueError("FIRECRAWL_MEDIA_STATE_MISSING")
        path = self.checkout / "state/firecrawl-usage.json"
        today = self.now.astimezone(timezone.utc).date().isoformat()
        data = {"version": 1, "day": today, "claimed_hashes": []}
        if path.exists():
            if path.is_symlink() or path.stat().st_size > 10000:
                raise ValueError("FIRECRAWL_STATE_INVALID")
            previous = json.loads(path.read_text(encoding="utf-8"))
            if (not isinstance(previous, dict) or previous.get("version") != 1
                    or not isinstance(previous.get("day"), str)
                    or not isinstance(previous.get("claimed_hashes"), list)
                    or len(previous["claimed_hashes"]) > MAX_CALLS_PER_DAY
                    or any(not isinstance(x, str) or len(x) != 64 for x in previous["claimed_hashes"])):
                raise ValueError("FIRECRAWL_STATE_INVALID")
            if previous["day"] == today:
                data = previous
            elif previous["day"] > today:
                raise ValueError("FIRECRAWL_CLOCK_ROLLBACK")
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
        if digest in data["claimed_hashes"] or len(data["claimed_hashes"]) >= self.limit:
            raise ValueError("FIRECRAWL_DAILY_QUOTA_EXHAUSTED")
        data["claimed_hashes"].append(digest)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, sort_keys=True) + "\n", encoding="utf-8")
        self.git(self.checkout, "add", "--", "state/firecrawl-usage.json")
        self.git(self.checkout, "-c", "user.name=DealRadar evidence",
                 "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
                 "commit", "-m", "Reserve bounded Firecrawl evidence request")
        self.git(self.checkout, "push", "origin", "HEAD:refs/heads/dealradar-media")

    def __call__(self, url, hosts, allowed_path):
        if not self.enabled():
            raise ValueError("FIRECRAWL_DISABLED")
        host = validate_merchant(url, hosts, allowed_path)
        self._claim(url)
        req = Request(
            ENDPOINT,
            data=json.dumps({"url": url, "formats": ["html"], "maxAge": 0,
                             "onlyMainContent": False}).encode("utf-8"),
            headers={"Authorization": "Bearer " + self.token,
                     "Content-Type": "application/json",
                     "User-Agent": "DealRadarEvidence/1.0"},
            method="POST",
        )
        try:
            with self.opener(req, timeout=30) as response:
                if response.status != 200:
                    raise ValueError("FIRECRAWL_HTTP_NOT_OK")
                body = response.read(MAX_RESPONSE + 1)
                if len(body) > MAX_RESPONSE:
                    raise ValueError("FIRECRAWL_RESPONSE_TOO_LARGE")
            result = json.loads(body)
            if not isinstance(result, dict) or result.get("success") is not True:
                raise ValueError("FIRECRAWL_SCRAPE_UNCONFIRMED")
            data = result.get("data")
            if not isinstance(data, dict):
                raise ValueError("FIRECRAWL_SCRAPE_UNCONFIRMED")
            html = data.get("html")
            metadata = data.get("metadata", {})
            if not isinstance(html, str) or not html or not isinstance(metadata, dict):
                raise ValueError("FIRECRAWL_HTML_MISSING")
            if metadata.get("statusCode") not in (None, 200):
                raise ValueError("FIRECRAWL_PAGE_NOT_200")
            final_url = metadata.get("url")
            if not isinstance(final_url, str):
                raise ValueError("FIRECRAWL_FINAL_URL_UNCONFIRMED")
            p = urlsplit(final_url)
            if (p.scheme != "https" or p.hostname != host or p.port not in (None, 443)
                    or p.username or p.password or p.query or p.fragment
                    or p.path.rstrip("/") != urlsplit(url).path.rstrip("/")
                    or not allowed_path(final_url)):
                raise ValueError("FIRECRAWL_FINAL_URL_MISMATCH")
            if len(html.encode("utf-8")) > MAX_RESPONSE:
                raise ValueError("FIRECRAWL_HTML_TOO_LARGE")
            return html
        except HTTPError as exc:
            # Never log HTTP bodies, headers or tokens; status-only diagnostics.
            status = exc.code
            if status in (401, 403):
                reason = "FIRECRAWL_AUTHORIZATION_FAILED"
            elif status == 402:
                reason = "FIRECRAWL_PROVIDER_CREDITS_EXHAUSTED"
            elif status == 429:
                reason = "FIRECRAWL_PROVIDER_RATE_LIMITED"
            elif 500 <= status <= 599:
                reason = "FIRECRAWL_PROVIDER_SERVER_ERROR"
            else:
                reason = "FIRECRAWL_PROVIDER_HTTP_ERROR"
            raise ValueError(reason) from None
        except (URLError, TimeoutError, ConnectionError, OSError) as exc:
            raise ValueError("FIRECRAWL_TRANSPORT_FAILED") from None
        except (json.JSONDecodeError, TypeError, UnicodeError) as exc:
            raise ValueError("FIRECRAWL_MALFORMED_RESPONSE") from None
