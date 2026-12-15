"""Bounded retrieval of active Swiss Awin feed URLs using the existing secret.

Retrieve only authenticated feedList metadata and allowlisted productdata hosts.
Do not print credentials, feed URLs or any individual tracking identifiers.
"""
import csv
import io
import os
from urllib.parse import quote, urlsplit, unquote
from urllib.request import Request, build_opener, HTTPSHandler
from .awin_promotions import NoRedirect
from .awin_stream_import import run as import_feed

MAX_LIST_BYTES = 5_000_000
MAX_EXTRA_FEEDS = 10


def authorized_feed_url(value):
    if not isinstance(value, str) or len(value) > 4096:
        return False
    try:
        parsed = urlsplit(value)
        return (parsed.scheme == "https" and parsed.hostname in
                {"productdata.awin.com", "productdata.awin1.com"}
                and not parsed.username and not parsed.password and
                parsed.port in (None, 443))
    except ValueError:
        return False


def key_from_working_feed_url(value):
    """Read private existing download credentials without ever printing them."""
    if not authorized_feed_url(value):
        return ""
    parts = urlsplit(value)
    path = parts.path.split("/")
    # Awin legacy product links place the datafeed key immediately after
    # /datafeed/download/apikey/{key}; never accept arbitrary hosts or fields.
    for index in range(len(path) - 3):
        if path[index:index + 3] == ["datafeed", "download", "apikey"]:
            candidate = unquote(path[index + 3])
            if candidate and len(candidate) <= 500 and "/" not in candidate:
                return candidate
    return ""


def select_ch_feeds(rows, existing_url="", limit=MAX_EXTRA_FEEDS):
    if not 0 <= limit <= MAX_EXTRA_FEEDS:
        raise ValueError("AWIN_EXTRA_FEED_LIMIT")
    candidates = []
    seen = {existing_url.strip()} if existing_url else set()
    for item in rows:
        if not isinstance(item, dict):
            continue
        url = (item.get("URL") or "").strip()
        if (str(item.get("Membership Status", "")).strip().lower() != "active"
                or str(item.get("Primary Region", "")).strip().upper() != "CH"
                or str(item.get("Datafeed Format", "")).strip().lower() != "awin"
                or not authorized_feed_url(url) or url in seen):
            continue
        seen.add(url)
        candidates.append((str(item.get("Last Imported", "")), url))
    candidates.sort(reverse=True)
    return [url for _, url in candidates[:limit]]


def retrieve_feed_list(key, *, opener=None):
    if not isinstance(key, str) or not key.strip() or len(key) > 500:
        raise ValueError("AWIN_DATAFEED_KEY_MISSING")
    if opener is None:
        opener = build_opener(HTTPSHandler(), NoRedirect()).open
    safe_key = quote(key.strip(), safe="")
    # Awin documents both the new feedList path and a legacy productdata
    # endpoint. Try the documented legacy host if the UI host rejects access.
    endpoints = (
        "https://ui.awin.com/productdata-darwin-download/publisher/3142204/"
        + safe_key + "/1/feedList",
        "https://productdata.awin.com/datafeed/list/apikey/" + safe_key,
    )
    from urllib.error import HTTPError
    last_error = None
    for endpoint in endpoints:
        try:
            with opener(Request(endpoint, method="GET"), timeout=30) as response:
                raw = response.read(MAX_LIST_BYTES + 1)
            if len(raw) > MAX_LIST_BYTES:
                raise ValueError("AWIN_FEED_LIST_SIZE_LIMIT")
            rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
            fields = set(rows[0]) if rows else set()
            if not {"URL", "Primary Region", "Membership Status", "Datafeed Format"}.issubset(fields):
                raise ValueError("AWIN_FEED_LIST_SCHEMA_UNSUPPORTED")
            return rows
        except HTTPError as exc:
            last_error = exc
            # Do not forward keys or error response bodies into logs.
            if exc.code not in (400, 401, 403, 404, 405, 406, 500, 502, 503):
                raise
    if last_error is not None:
        raise last_error
    raise ValueError("AWIN_FEED_LIST_UNAVAILABLE")


def enrich(*, key=None, existing_url=None, fetch_list=retrieve_feed_list,
           importer=import_feed):
    key = key if key is not None else os.getenv("AWIN_DATAFEED_KEY", "")
    existing_url = existing_url if existing_url is not None else os.getenv("AWIN_FEED_URL", "")
    working_key = key_from_working_feed_url(existing_url)
    keys = []
    # Prefer the credential already proven by the successful 182633-row feed.
    for candidate in (working_key, key):
        if candidate and candidate not in keys:
            keys.append(candidate)
    if not keys:
        return {"status": "AWIN_EXTRA_FEEDS_KEY_MISSING", "attempted": 0, "succeeded": 0}
    rows = None
    last_error = None
    for candidate in keys:
        try:
            rows = fetch_list(candidate)
            break
        except Exception as exc:
            last_error = exc
            if getattr(exc, "code", None) not in (401, 403, 404):
                break
    if rows is None:
        exc = last_error
        # No secret, full URL or HTTP response body is ever logged.
        return {"status": "AWIN_FEED_LIST_UNAVAILABLE", "error_type": type(exc).__name__,
                **({"http_code": exc.code} if hasattr(exc, "code") else {}),
                "attempted": 0, "succeeded": 0}
    feeds = select_ch_feeds(rows, existing_url)
    passed = 0
    failures = {}
    for url in feeds:
        try:
            importer(url, append=True)
            passed += 1
        except Exception as exc:
            code = type(exc).__name__
            failures[code] = failures.get(code, 0) + 1
    return {"status": "AWIN_EXTRA_CH_FEEDS_CHECKED", "attempted": len(feeds),
            "succeeded": passed, "failures": failures}


if __name__ == "__main__":
    import json
    print(json.dumps(enrich(), sort_keys=True))
