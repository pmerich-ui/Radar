"""Read live offers privately; match exact product URLs against authorized feed.
Only aggregate coverage leaves the process. No promotion-level price is
treated as a product price; no inferred shipping or image rights.
"""
import csv
import gzip
import json
import os
from pathlib import Path
from decimal import Decimal, InvalidOperation
from collections import Counter
from .awin_promotions import collect, valid_url

def enrich(offers, feed_rows):
    index = {}
    for row in feed_rows:
        url = row.get("merchant_deep_link")
        if url and valid_url(url):
            index.setdefault(url, []).append(row)
    counts = Counter()
    matched = []
    for offer in offers:
        counts["offers"] += 1
        if valid_url(offer.get("urlTracking"), affiliate=True):
            counts["promotion_tracking"] += 1
        advertiser = offer.get("advertiser") or {}
        merchant_id = advertiser.get("id") or advertiser.get("advertiserId")
        for row in index.get(offer.get("url"), []):
            if not merchant_id or str(merchant_id) != str(row.get("merchant_id")):
                continue
            if row.get("currency") != "CHF":
                continue
            try:
                price = Decimal(row.get("search_price", ""))
                if not price.is_finite() or price <= 0:
                    continue
            except (InvalidOperation, TypeError):
                continue
            if not valid_url(row.get("merchant_image_url")) or not valid_url(row.get("aw_deep_link"), affiliate=True):
                continue
            matched.append(row)
            counts["product_matches"] += 1
    return dict(counts), matched

def main(offers_snapshot=None):
    if offers_snapshot is None:
        summary, offers = collect(os.getenv("AWIN_PUBLISHER_ID","3142204").strip(),os.getenv("AWIN_API_TOKEN","").strip())
    else:
        summary, offers = offers_snapshot
    feed = Path(os.getenv("RUNNER_TEMP", "/tmp")) / "awin-products.csv"
    rows = []
    if feed.is_file():
        with feed.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
    counts, matches = enrich(offers, rows)
    print(json.dumps({"status":summary["status"], "coverage":counts,
        "feed_available":feed.is_file(), "matched_products":len(matches),
        "publishable_products":0, "remaining":["fresh_price", "stock", "Swiss_delivery", "image_rights", "affiliate_attribution"]}))
if __name__ == "__main__":
    main()
