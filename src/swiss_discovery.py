"""Private bridge from joined CH promotions to the existing double-check pipeline."""
import csv
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import re
from urllib.parse import urlsplit

from .awin_enhanced_feed import _link, _fetch, _join_existing, _https
from .merchant_product_data import same_product


def candidate(offer, url, products):
    merchant = offer.get("advertiser") or {}
    mid = str(merchant.get("id") or merchant.get("advertiserId") or "")
    regions = offer.get("regions") or {}
    if not (merchant.get("joined") is True and mid.isdigit() and offer.get("promotionId")
            and (regions.get("all") is True or any(r.get("countryCode") == "CH"
                 for r in regions.get("list", []) if isinstance(r, dict)))):
        return
    if len(products) != 1 or not _https(url):
        return
    target = urlsplit(url)
    if (target.hostname != urlsplit(offer["url"]).hostname or target.query or target.fragment
            or not target.path.strip("/") or "\\" in url):
        return
    p = products[0]
    if not (p.get("in_stock") is True and p.get("swiss_delivery_hint") is True
            and p.get("currency") == "CHF" and p.get("product_url") == url):
        return
    title = p.get("title")
    if not isinstance(title, str) or not 3 <= len(title.strip()) <= 120:
        return
    if re.search(r"[<>%\r\n]|https?:|\b(?:CHF|EUR|Rabatt|Sale|gratis|kostenlos|discount)\b", title, re.I):
        return
    price = Decimal(p["price"])
    if not price.is_finite() or not 0 < price <= 100000 or price != price.quantize(Decimal(".01")):
        return
    identity = target.hostname + target.path.rstrip("/")
    return dict(merchant_id=mid, aw_product_id="shop-"+sha256(identity.encode()).hexdigest()[:24],
                merchant_deep_link=url, merchant_name=target.hostname, product_name=title.strip(),
                currency="CHF", in_stock="true", search_price=str(price), merchant_image_url="")


def add_private(feed, candidates, token, reader=_fetch):
    if not candidates or not token:
        return 0
    from .verified_product_media import sales_price_rank, seasonal_rank
    now = datetime.now(timezone.utc)
    known = set()
    if feed.is_file():
        with feed.open(encoding="utf-8-sig", newline="") as fh:
            known.update(r["merchant_deep_link"] for r in csv.DictReader(fh) if r.get("merchant_deep_link"))
    fresh = []
    attempts = 0
    for row in sorted(candidates, key=lambda r: (sales_price_rank(r), seasonal_rank(r, now),
                                                  Decimal(r["search_price"]))):
        url = row["merchant_deep_link"]
        if attempts >= 3:
            break
        if any(same_product(existing, url) for existing in known):
            continue
        known.add(url)
        attempts += 1
        try:
            link = _link(row["merchant_id"], url, token, reader)
        except (OSError, ValueError, TypeError) as exc:
            if getattr(exc, "code", None) in (401, 403, 429):
                break
            continue
        if link:
            fresh.append(dict(row, aw_deep_link=link))
    return _join_existing(feed, fresh, now.isoformat())


def rotate_links(links, state, now):
    def previous(url):
        return state.get(sha256(url.encode()).hexdigest(), 0)
    return sorted((url for url in links if now-previous(url) >= 21600),
                  key=lambda url: (previous(url), url))[:5]


def collect_seed(pool, row, hour):
    """Only URLs, never a converted foreign price. Keep a rotating bounded sample."""
    import heapq
    mid = row.get("merchant_id") or ""
    url = row.get("merchant_deep_link") or ""
    if not mid.isdigit() or not url.startswith("https://") or len(url) > 1024:
        return
    if (row.get("in_stock") or "").casefold() not in {"yes", "1", "true"}:
        return
    if mid not in pool and len(pool) >= 100:
        return
    bucket = pool.setdefault(mid, [])
    item = (sha256((hour + url).encode()).digest(), url)
    if len(bucket) < 30:
        heapq.heappush(bucket, item)
    elif item > bucket[0]:
        heapq.heapreplace(bucket, item)


def seed_links(pool, offer):
    merchant = offer.get("advertiser") or {}
    mid = str(merchant.get("id") or merchant.get("advertiserId") or "")
    host = urlsplit(offer["url"]).hostname
    result = set()
    for url in pool.get(mid, []):
        try:
            if _https(url) and urlsplit(url).hostname == host and not urlsplit(url).query:
                result.add(url.split("#")[0])
        except ValueError:
            continue
    return result
