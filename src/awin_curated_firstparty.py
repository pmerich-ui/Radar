"""One verified first-party Swiss retailer product + Awin Link Builder.

No third-party feed invented: the product originates on the live joined merchant's
official website. An authenticated Awin tracking link must separately validate.
The resulting private row is never publishable until the merchant evidence builder
re-fetches the official page and independently matches exact price, stock, CH
shipping and publisher attribution.
"""
import argparse
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from urllib.robotparser import RobotFileParser

from .awin_enhanced_feed import _fetch, _link, _join_existing
from .merchant_campaign_runner import read
from .merchant_firstparty_ai_eyewear import PURCHASE_PAGE, HOST, extract_firstparty

ADVERTISER = "132251"
TITLE = "Even G2 Smart Glasses"
INTERNAL_ID = "curated-even-g2-base"


def joined_merchant(path):
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    if doc.get("status") != "COMPLETED" or not isinstance(doc.get("merchants"), list):
        return None
    for item in doc["merchants"]:
        if isinstance(item, dict) and str(item.get("advertiser_id", "")) == ADVERTISER:
            return str(item.get("name") or "AI Eyewear Schweiz")[:60]
    return None


def run(merchants, feed, token, *, now=None, reader=read, link_api=_link):
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if not token:
        return {"status": "CURATED_AWIN_TOKEN_MISSING", "added": 0}
    try:
        partner = joined_merchant(merchants)
        if not partner:
            return {"status": "CURATED_MERCHANT_NOT_JOINED", "added": 0}
        feed = Path(feed)
        if not feed.is_file():
            return {"status": "CURATED_PRIVATE_FEED_MISSING", "added": 0}
        with feed.open(encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                if (str(row.get("merchant_id", "")) == ADVERTISER
                        and row.get("product_name", "").strip().lower() == TITLE.lower()
                        and row.get("currency") == "CHF"):
                    return {"status": "CURATED_EXISTING_AWIN_PRODUCT", "added": 0}
        robots = RobotFileParser()
        robots.parse(reader("https://" + HOST + "/robots.txt", {HOST}).splitlines())
        if not robots.can_fetch("DealRadarProductResearch", PURCHASE_PAGE):
            return {"status": "CURATED_ROBOTS_DISALLOWED", "added": 0}
        permitted = lambda url: robots.can_fetch("DealRadarProductResearch", url)
        page = reader(PURCHASE_PAGE, {HOST}, permitted)
        products = extract_firstparty(page, merchant_id=ADVERTISER,
                                      title=TITLE, target_url=PURCHASE_PAGE)
        if len(products) != 1:
            return {"status": "CURATED_FIRSTPARTY_PROOF_UNAVAILABLE", "added": 0}
        tracked = link_api(ADVERTISER, PURCHASE_PAGE, token, _fetch)
        if not tracked:
            return {"status": "CURATED_AWIN_TRACKING_LINK_UNAVAILABLE", "added": 0}
        product = products[0]
        row = {
            "merchant_id": ADVERTISER, "aw_product_id": INTERNAL_ID,
            "product_name": TITLE, "merchant_name": partner,
            "currency": "CHF", "in_stock": "true", "search_price": product["price"],
            "merchant_deep_link": PURCHASE_PAGE, "aw_deep_link": tracked,
            "merchant_image_url": "",
        }
        added = _join_existing(feed, [row], now.isoformat())
        return {"status": "CURATED_VERIFIED_FIRSTPARTY_CANDIDATE",
                "added": added, "merchant_firstparty_verified": True,
                "awin_attribution_verified": True}
    except Exception as exc:
        # Never print sensitive source URLs, tokens, tracking IDs or response bodies.
        return {"status": "CURATED_RETAILER_CHECK_FAILED",
                "error_type": type(exc).__name__, "added": 0}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--merchants", required=True)
    p.add_argument("--feed", required=True)
    args = p.parse_args()
    print(json.dumps(run(args.merchants, args.feed,
                         os.getenv("AWIN_API_TOKEN", "").strip()), sort_keys=True))


if __name__ == "__main__":
    main()
