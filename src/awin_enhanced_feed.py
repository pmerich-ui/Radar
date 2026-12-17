"""Optional read-only Awin enhanced-feed product source.

Uses the existing publisher bearer token, exact joined advertiser IDs, and the
official product-feed and Link Builder endpoints. Candidate data remain runner
private; independently verified merchant price, Swiss delivery and attribution
are still required before any publication.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import csv
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import parse_qs, urlsplit
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPSHandler

from .awin_promotions import NoRedirect

API = "https://api.awin.com"
LOCALES = ("de_CH", "de_DE", "en_GB")
MAX_BODY = 48 * 1024 * 1024
MAX_LINES = 250000
MAX_LINKS = 3
REQUIRED = {
    "merchant_id", "aw_product_id", "currency", "in_stock", "search_price",
    "merchant_deep_link", "aw_deep_link", "product_name", "merchant_name",
    "merchant_image_url", "feed_retrieved_at",
}


def _https(value):
    if not isinstance(value, str) or len(value) > 2048:
        return False
    try:
        p = urlsplit(value)
    except ValueError:
        return False
    return p.scheme == "https" and bool(p.hostname) and not p.username and not p.password and p.port in (None, 443)


def _fetch(path, token, *, payload=None, opener=None):
    if not token or not isinstance(token, str) or not path.startswith("/"):
        raise ValueError("AWIN_ENHANCED_AUTH_OR_PATH_INVALID")
    url = API + path
    if urlsplit(url).hostname != "api.awin.com":
        raise ValueError("AWIN_ENHANCED_HOST_INVALID")
    if opener is None:
        opener = build_opener(HTTPSHandler(), NoRedirect()).open
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    req = Request(url, data=body, method="GET" if body is None else "POST",
                  headers={
                      "Authorization": "Bearer " + token,
                      # Enhanced feeds are JSONL, not application/json. Awin may
                      # return 406 for a restrictive content-negotiation header.
                      "Accept": "*/*" if "/awinfeeds/download/" in path else "application/json",
                      **({"Content-Type": "application/json"} if body is not None else {}),
                  })
    with opener(req, timeout=40) as response:
        if response.status != 200:
            raise ValueError("AWIN_ENHANCED_HTTP_NOT_200")
        content = response.read(MAX_BODY + 1)
        if len(content) > MAX_BODY:
            raise ValueError("AWIN_ENHANCED_RESPONSE_TOO_LARGE")
        return content


def _decode_feed(raw):
    if not isinstance(raw, bytes):
        raise ValueError("AWIN_ENHANCED_INVALID_JSONL")
    rows = []
    for number, line in enumerate(raw.splitlines(), 1):
        if number > MAX_LINES:
            raise ValueError("AWIN_ENHANCED_LINE_LIMIT")
        if not line.strip():
            continue
        try:
            doc = json.loads(line)
        except (ValueError, TypeError):
            raise ValueError("AWIN_ENHANCED_INVALID_JSONL") from None
        if not isinstance(doc, dict) or "error" in doc:
            raise ValueError("AWIN_ENHANCED_INCOMPLETE_FEED")
        rows.append(doc)
    return rows


def _price(value, currency):
    if isinstance(value, dict):
        currency = value.get("currency", value.get("priceCurrency", currency))
        value = value.get("price", value.get("value", value.get("amount")))
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        return None
    price = str(value).strip()
    if price.startswith("CHF "):
        currency, price = "CHF", price[4:]
    if price.endswith(" CHF"):
        currency, price = "CHF", price[:-4]
    if currency != "CHF" or not re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,2})?", price):
        return None
    try:
        d = Decimal(price)
    except InvalidOperation:
        return None
    return str(d) if d.is_finite() and Decimal("0.01") <= d <= Decimal("100000") else None


def _candidate(document, merchant_id):
    if not isinstance(document, dict):
        return None
    meta = document.get("meta") or {}
    if not isinstance(meta, dict):
        return None
    if "advertiser_id" in meta and str(meta["advertiser_id"]) != merchant_id:
        return None
    basic = document.get("product_basic") or document
    availability = document.get("product_availability") or document
    price_section = document.get("product_price") or document
    if not all(isinstance(x, dict) for x in (basic, availability, price_section)):
        return None
    if any(str(x.get("adult", "")).strip().lower() in {"yes", "true", "1"} for x in (document, basic)):
        return None
    stock = availability.get("availability", availability.get("stock_status", ""))
    if not isinstance(stock, str) or stock.lower() not in {"in_stock", "instock"}:
        return None
    title, product_id = basic.get("title"), basic.get("id")
    url = basic.get("link")
    if (not isinstance(title, str) or not title.strip() or len(title) > 150
            or not isinstance(product_id, (str, int)) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", str(product_id))
            or not _https(url)):
        return None
    price = _price(price_section.get("price"), price_section.get("currency"))
    if not price:
        return None
    image = basic.get("image_link", "")
    if image and not _https(image):
        image = ""
    return {"id": str(product_id), "title": title.strip(), "url": url, "price": price, "image": image}


def _tracked_url(url, merchant_id, publisher="3142204"):
    if not _https(url):
        return False
    p = urlsplit(url)
    if p.hostname not in ("www.awin1.com", "awin1.com") or p.path != "/cread.php":
        return False
    q = parse_qs(p.query)
    return (q.get("awinmid") == [merchant_id] and q.get("awinaffid") == [publisher]
            and q.get("ued") is not None and len(q["ued"]) == 1 and _https(q["ued"][0]))


def _link(merchant_id, destination, token, reader):
    body = {"advertiserId": int(merchant_id), "destinationUrl": destination, "shorten": False}
    raw = reader(f"/publishers/3142204/linkbuilder/generate", token, payload=body)
    try:
        result = json.loads(raw)
    except (ValueError, TypeError):
        return None
    link = result.get("url") if isinstance(result, dict) else None
    if not _tracked_url(link, merchant_id):
        return None
    if parse_qs(urlsplit(link).query)["ued"] != [destination]:
        return None
    return link


def _join_existing(feed, new_rows, stamp):
    feed = Path(feed)
    if not new_rows:
        return 0
    # A validated alternate source can bootstrap a private feed if the main
    # download failed. An existing malformed schema is never overwritten.
    header = sorted(REQUIRED | {"dealradar_image_source"})
    existing = set()
    if feed.is_file():
        with feed.open(encoding="utf-8-sig", newline="") as source:
            current = csv.DictReader(source)
            header = current.fieldnames
            if not header or not REQUIRED.issubset(set(header)):
                raise ValueError("AWIN_ENHANCED_MERGE_SCHEMA_UNSUPPORTED")
            if "dealradar_image_source" not in header:
                header = [*header, "dealradar_image_source"]
            existing = {str(r.get("merchant_id")) + ":" + str(r.get("aw_product_id"))
                        for r in current}
    fresh = []
    for row in new_rows:
        key = row["merchant_id"] + ":" + row["aw_product_id"]
        if key not in existing:
            fresh.append(row)
            existing.add(key)
    new_rows = fresh
    if not new_rows:
        return 0
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", dir=feed.parent,
                                     delete=False, suffix=".tmp") as sink:
        temp = Path(sink.name)
        writer = csv.DictWriter(sink, fieldnames=header, extrasaction="ignore")
        writer.writeheader()
        if feed.is_file():
            with feed.open(encoding="utf-8-sig", newline="") as source:
                for row in csv.DictReader(source):
                    writer.writerow(row)
        for row in new_rows:
            row["feed_retrieved_at"] = stamp
            writer.writerow(row)
    try:
        os.chmod(temp, 0o600)
        temp.replace(feed)
    finally:
        temp.unlink(missing_ok=True)
    return len(new_rows)


def run(merchants_path, feed_path, token, *, now=None, reader=_fetch, inventory_path=None):
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if not token:
        return {"status": "AWIN_ENHANCED_TOKEN_MISSING", "products_added": 0}
    doc = json.loads(Path(merchants_path).read_text(encoding="utf-8"))
    if doc.get("status") != "COMPLETED" or not isinstance(doc.get("merchants"), list):
        return {"status": "AWIN_JOINED_MERCHANTS_UNVERIFIED", "products_added": 0}
    merchants = [m for m in doc["merchants"]
                 if isinstance(m, dict) and re.fullmatch(r"[1-9][0-9]{0,11}", str(m.get("advertiser_id", "")))]
    if not merchants:
        return {"status": "AWIN_NO_JOINED_MERCHANTS", "products_added": 0}
    regional = [m for m in merchants if str(m.get("region_hint", "")).upper() in {"CH", "CHE", "SWITZERLAND", "SCHWEIZ"}]
    # Stable rotation through the full merchant × locale matrix. Using
    # hour modulo both dimensions skipped combinations when sizes shared a
    # divisor. Retain exactly one feed request per hourly run.
    # Give CH feeds three slots in four, reserving one for other joined merchants.
    others = [m for m in merchants if m not in regional]
    tick = now.toordinal() * 24 + now.hour
    pool = regional or merchants
    if others and regional:
        if tick % 4 == 3:
            pool, tick = others, tick // 4
        else:
            tick -= tick // 4
    merchants = sorted({str(m["advertiser_id"]): m for m in pool}.values(),
                       key=lambda m: str(m["advertiser_id"]))
    hour = tick
    selected = merchants[hour % len(merchants)]
    merchant_id = str(selected["advertiser_id"])
    locale = LOCALES[(hour // len(merchants)) % len(LOCALES)]
    if inventory_path is not None and Path(inventory_path).is_file():
        try:
            entries = json.loads(Path(inventory_path).read_text(encoding="utf-8"))
            joined = {str(m["advertiser_id"]): m for m in doc["merchants"]
                      if isinstance(m, dict) and str(m.get("status_hint", "")).lower() == "active"}
            valid = sorted({(str(x["advertiser_id"]), x["locale"]) for x in entries
                            if isinstance(x, dict) and str(x.get("advertiser_id")) in joined
                            and isinstance(x.get("locale"), str) and re.fullmatch(r"[a-z]{2}_[A-Z]{2}", x["locale"])})
        except (OSError, ValueError, KeyError, TypeError):
            return {"status": "AWIN_ENHANCED_INVENTORY_INVALID", "products_added": 0}
        if not valid:
            return {"status": "AWIN_NO_USABLE_ADVERTISED_ENHANCED_ROUTE", "products_added": 0}
        # Prioritize actual Swiss localized feeds, then rotate all other
        # advertised entries; one GET only, never probe unsupported merchants.
        swiss = [pair for pair in valid if pair[1].endswith("_CH")]
        other = [pair for pair in valid if pair not in swiss]
        tick = now.toordinal()*24 + now.hour
        pool = other if swiss and other and tick % 4 == 3 else (swiss or other)
        offset = tick//4 if pool is other and swiss else (tick-tick//4 if swiss and other else tick)
        merchant_id, locale = pool[offset % len(pool)]
        selected = joined[merchant_id]
    try:
        raw = reader(f"/publishers/3142204/awinfeeds/download/{merchant_id}-retail-{locale}.jsonl", token)
        documents = _decode_feed(raw)
        candidates = []
        unique = set()
        # Do not spend the three link-builder calls on products already in
        # this run's feed. Current merchant verification remains independent.
        existing = set()
        if Path(feed_path).is_file():
            with Path(feed_path).open(encoding="utf-8-sig", newline="") as source:
                existing = {str(r.get("aw_product_id")) for r in csv.DictReader(source)
                            if str(r.get("merchant_id")) == merchant_id}
        for doc in documents:
            item = _candidate(doc, merchant_id)
            if item is None or item["id"] in unique or item["id"] in existing:
                continue
            unique.add(item["id"])
            candidates.append(item)
        from .verified_product_media import sales_price_rank, seasonal_rank
        candidates.sort(key=lambda item: (
            sales_price_rank({"search_price": item["price"]}),
            seasonal_rank({"product_name": item["title"]}, now),
            Decimal(item["price"]), item["id"]))
        eligible_count = len(candidates)
        if eligible_count > 2 * MAX_LINKS:
            cycle = hour // (len(merchants) * len(LOCALES))
            # Keep the leading affordable offer and rotate the two discovery slots.
            start = cycle * (MAX_LINKS - 1) % (eligible_count - 1) + 1
            candidates = candidates[:1] + candidates[start:] + candidates[1:start]
        candidates = candidates[:MAX_LINKS]
        confirmed = []
        link_failures = 0
        for item in candidates:
            try:
                link = _link(merchant_id, item["url"], token, reader)
            except HTTPError as exc:
                # Only item-specific errors may be bypassed. Stop on
                # authorization, rate-limit or infrastructure failures.
                if exc.code not in (400, 404, 422):
                    raise
                link_failures += 1
                continue
            if link is None:
                continue
            confirmed.append({
                "merchant_id": merchant_id, "aw_product_id": item["id"],
                "product_name": item["title"], "merchant_name": str(selected.get("name", ""))[:60],
                "currency": "CHF", "in_stock": "true", "search_price": item["price"],
                "aw_deep_link": link, "merchant_deep_link": item["url"],
                "merchant_image_url": item["image"], "feed_retrieved_at": now.isoformat(),
                # Same documented Awin platform-image grant as a legacy Awin
                # datafeed. Actual joined active membership and bytes are still
                # independently verified by awin_image_rights.bind_photo.
                "dealradar_image_source": "authenticated_awin_datafeed" if item["image"] else "",
            })
        added = _join_existing(feed_path, confirmed, now.isoformat())
        return {"status": "AWIN_ENHANCED_CHECKED", "products_candidates": len(candidates),
                "publisher_links_confirmed": len(confirmed), "products_added": added,
                "eligible_candidates": eligible_count, "item_link_failures": link_failures}
    except HTTPError as exc:
        return {"status": "AWIN_ENHANCED_UNAVAILABLE" if exc.code in (404, 422)
                else "AWIN_ENHANCED_REQUEST_FAILED", "http_code": exc.code, "products_added": 0}
    except Exception as exc:
        return {"status": "AWIN_ENHANCED_BLOCKED", "error_type": type(exc).__name__, "products_added": 0}


def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--merchants", required=True)
    p.add_argument("--feed", required=True)
    args = p.parse_args()
    root = os.getenv("RUNNER_TEMP")
    inventory = Path(root) / "awin-enhanced-inventory.json" if root else None
    result = run(args.merchants, args.feed, os.getenv("AWIN_API_TOKEN", "").strip(), inventory_path=inventory)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] in {
        "AWIN_ENHANCED_CHECKED", "AWIN_ENHANCED_UNAVAILABLE", "AWIN_NO_JOINED_MERCHANTS", "AWIN_NO_USABLE_ADVERTISED_ENHANCED_ROUTE",
        "AWIN_JOINED_MERCHANTS_UNVERIFIED"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
