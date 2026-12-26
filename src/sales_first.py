"""Sales-first selection; no publishing calls, additional spend or private logs."""
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import heapq
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

SAMPLE_PER_MERCHANT = 24
MAX_MERCHANTS = 100
CHECK_LIMIT = 45
FIELDS = ("merchant_id", "aw_product_id", "currency", "in_stock", "search_price",
          "merchant_deep_link", "aw_deep_link", "merchant_image_url", "product_name", "merchant_name")

# Soft exploration categories, not product claims or verified demand.
CATEGORY = re.compile(r"auto(zubehör|pflege)|car (care|clean|accessor)|küchen|kitchen|schneid|wasserkocher|werkzeug|schraub|tool|ladegerät|charger|handy|smartphone|haushalt|reinig|cleaning|rasier|trimmer|pflege|groom", re.I)

def category_rank(row):
    return int(not CATEGORY.search(str(row.get("product_name", ""))))

def sample(pool, row, hour):
    """Keep only a bounded rotating private sample of authenticated feed rows."""
    if row.get("currency") == "CHF" or str(row.get("in_stock", "")).lower() not in {"1", "true", "yes"}:
        return
    item = {k: row.get(k) or "" for k in FIELDS}
    mid, pid = item["merchant_id"], item["aw_product_id"]
    if not mid.isdigit() or not pid.isdigit() or any(len(v) > 2048 for v in item.values()):
        return
    if not all(item[k].startswith("https://") for k in ("merchant_deep_link", "aw_deep_link", "merchant_image_url")):
        return
    if not item["product_name"] or not item["merchant_name"]:
        return
    if mid not in pool and len(pool) >= MAX_MERCHANTS:
        return
    bucket = pool.setdefault(mid, [])
    rank = hashlib.sha256((hour + ":" + mid + ":" + pid).encode()).hexdigest()
    # Some of the rotating sample favours useful low-friction categories;
    # the remaining hash ranks keep other products in exploration.
    if int(rank[:2], 16) < 128:
        rank = ("1" if category_rank(item) == 0 else "0") + rank
    else:
        rank = "1" + rank
    if any(x[1] == pid for x in bucket):
        return
    entry = (rank, pid, item)
    if len(bucket) < SAMPLE_PER_MERCHANT:
        heapq.heappush(bucket, entry)
    elif rank > bucket[0][0]:
        heapq.heapreplace(bucket, entry)

def save_samples(root, pool, hour, *, append=False):
    import os, tempfile
    path = Path(root) / "awin-photo-candidates.json"
    if append and path.is_file():
        for row in json.loads(path.read_text()):
            sample(pool, row, hour)
    if not pool:
        return
    rows = [item for bucket in pool.values() for _, _, item in sorted(bucket, reverse=True)]
    with tempfile.NamedTemporaryFile("w", dir=root, delete=False) as stream:
        json.dump(rows, stream)
        name = Path(stream.name)
    try:
        os.chmod(name, 0o600)
        name.replace(path)
    finally:
        name.unlink(missing_ok=True)

def normalized_title(value):
    return " ".join(unicodedata.normalize("NFKC", str(value or "")).casefold().split())

def source(root, *, now=None, reader=None, limit=CHECK_LIMIT):
    """Discover literal live CHF prices, NEVER convert foreign feed prices.
    Awin's authenticated exact product ID, link and photo remain unchanged.
    Independent merchant evidence + image/rights validation still follow.
    """
    from .awin_image_rights import joined_ids
    from .awin_enhanced_feed import _join_existing
    from .merchant_evidence_builder import _affiliate_from_feed
    from .merchant_product_data import extract
    from .merchant_campaign_runner import read
    from .awin_promotions import valid_url
    import csv
    root = Path(root)
    now = now or datetime.now(timezone.utc)
    reader = reader or read
    results = {"status": "NO_PHOTO_CANDIDATE_INPUT", "checked": 0, "added": 0}
    path = root / "awin-photo-candidates.json"
    members = joined_ids(root / "awin-merchants.json")
    if not path.is_file() or not members or not 1 <= limit <= CHECK_LIMIT:
        return results
    rows = json.loads(path.read_text())
    if not isinstance(rows, list) or len(rows) > MAX_MERCHANTS * SAMPLE_PER_MERCHANT:
        return results
    feed = root / "awin-products.csv"
    existing = set()
    if feed.is_file():
        with feed.open(encoding="utf-8-sig", newline="") as f:
            existing = {(r.get("merchant_id"), r.get("aw_product_id")) for r in csv.DictReader(f)}
    groups = defaultdict(list)
    for row in rows:
        if not isinstance(row, dict) or row.get("merchant_id") not in members or (row.get("merchant_id"), row.get("aw_product_id")) in existing:
            continue
        if (not row.get("merchant_image_url") or not row.get("product_name")
                or not valid_url(row.get("merchant_deep_link")) or not _affiliate_from_feed(row)):
            continue
        groups[row["merchant_id"]].append(row)
    for mid, items in groups.items():
        items.sort(key=lambda row: hashlib.sha256((str(now.toordinal()*24+now.hour)+":"+str(row["aw_product_id"])).encode()).hexdigest())
    # Round-robin across active merchants; rotate merchant order each hour.
    merchants = sorted(groups)
    if merchants:
        index = int(now.timestamp() // 3600) % len(merchants)
        merchants = merchants[index:] + merchants[:index]
    robots, added = {}, []
    results["status"] = "PHOTO_CANDIDATES_LIVE_CHECKED"
    while merchants and results["checked"] < limit:
        for mid in merchants:
            if results["checked"] >= limit:
                break
            row = groups[mid].pop(0)
            results["checked"] += 1
            url = row["merchant_deep_link"]
            try:
                host = urlsplit(url).hostname
                if host not in robots:
                    rules = RobotFileParser()
                    rules.parse(reader("https://" + host + "/robots.txt", {host}).splitlines())
                    robots[host] = rules
                allowed = lambda dest: robots[host].can_fetch("DealRadarProductResearch", dest)
                if not allowed(url):
                    continue
                exact = [p for p in extract(reader(url, {host}, allowed), url)
                         if p.get("currency") == "CHF" and p.get("in_stock") is True
                         and p.get("swiss_delivery_hint") is True
                         and normalized_title(p.get("title")) == normalized_title(row["product_name"])]
                if len(exact) != 1:
                    continue
                price = Decimal(exact[0]["price"])
                if not price.is_finite() or not 0 < price <= 100000 or price != price.quantize(Decimal(".01")):
                    continue
                added.append(dict(row, currency="CHF", search_price=str(price), in_stock="true",
                                  dealradar_image_source="authenticated_awin_datafeed"))
            except (OSError, ValueError, TypeError, KeyError, InvalidOperation):
                continue
        merchants = [m for m in merchants if groups[m]]
    results["added"] = _join_existing(feed, added, now.isoformat())
    return results

def offer_id(row):
    return hashlib.sha256((str(row.get("merchant_id", "")) + ":" + str(row.get("aw_product_id", ""))).encode()).hexdigest()[:24]

def previously_staged(root):
    ids = set()
    for path in (Path(root) / "content-locks").glob("*.json"):
        try:
            data = json.loads(path.read_text())
            value = data.get("offer_id")
            if isinstance(value, str) and re.fullmatch(r"[a-f0-9]{24}", value):
                ids.add(value)
        except (OSError, ValueError, AttributeError):
            continue
    return ids

def legacy_staged(root, row):
    """Recognise old semantic locks without deleting them or claiming a sale."""
    try:
        price = format(float(row["search_price"]), ".2f")
        aliases = {price, price.rstrip("0").rstrip("."), str(float(price)), str(row["search_price"])}
        # Include pre-QR and earlier typographic/video keys.
        for kind in ("image", "image_product_qr_v1", "video", "video_product_showcase"):
            for suffix in ("", "_erco227"):
                for value in aliases:
                    key = hashlib.sha256("|".join((kind + suffix, str(row["merchant_id"]), str(row["aw_product_id"]), value)).encode()).hexdigest()
                    if (Path(root) / "content-locks" / (key + ".json")).is_file():
                        return True
    except (ValueError, TypeError, KeyError):
        pass
    return False

def guide_allowed(root):
    """Permit at most one guide per four distinct new product schedules in recent
    real worker history. A schedule is not a confirmed public post or sale.
    Existing records lack category proof and are not credited retroactively.
    """
    try:
        history = json.loads((Path(root) / "state/hourly-health.json").read_text())["history"][-48:]
        products = {r["affiliate_offer_scheduled"] for r in history
                    if r.get("delivery") == "SCHEDULED" and isinstance(r.get("affiliate_offer_scheduled"), str)
                    and re.fullmatch(r"[a-f0-9]{24}", r["affiliate_offer_scheduled"])}
        guides = sum(r.get("delivery") == "SCHEDULED" and r.get("guide_scheduled") is True for r in history)
        return len(products) >= 4 * (guides + 1)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return False

if __name__ == "__main__":
    import os
    print(json.dumps(source(os.environ["RUNNER_TEMP"]), sort_keys=True))
