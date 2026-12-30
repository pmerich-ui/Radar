"""Independent live merchant JSON-LD and current Awin feed evidence builder.

Only emits private runner-local evidence for products with matching live CHF price,
in-stock flag, documented shipping destination CH, and exact Awin publisher link.
Images are bound only from the authenticated Awin feed and joined active merchant.
"""
from __future__ import annotations
import argparse
import csv
from collections import Counter
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import time
from urllib.parse import parse_qs, urlsplit
from urllib.robotparser import RobotFileParser

from .awin_promotions import valid_url
from .merchant_campaign_runner import read
from .merchant_product_data import extract, diagnose
from .merchant_firstparty_ai_eyewear import extract_firstparty, PURCHASE_PAGE
from .firecrawl_merchant import FirecrawlFallback

PUBLISHER = "3142204"


def _fresh(row, now):
    # The feed's own product timestamp is optional and may describe a merchant
    # update rather than the verified Awin download. Prefer our importer stamp.
    value = row.get("feed_retrieved_at") or row.get("last_updated")
    try:
        stamp = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except (TypeError, ValueError):
        raise ValueError("INVALID_FEED_TIMESTAMP") from None
    if stamp.tzinfo is None:
        raise ValueError("INVALID_FEED_TIMESTAMP")
    if not timedelta(0) <= now - stamp <= timedelta(hours=6):
        raise ValueError("STALE_FEED")
    return True


def _affiliate_from_feed(row):
    url = row.get("aw_deep_link", "")
    if not valid_url(url, affiliate=True):
        return False
    p = urlsplit(url)
    if p.hostname not in {"www.awin1.com", "awin1.com"}:
        return False
    params = parse_qs(p.query, keep_blank_values=True)
    if p.path == "/pclick.php":
        return (params.get("a") == [PUBLISHER] and params.get("m") == [str(row.get("merchant_id"))]
                and str(row.get("aw_product_id", "")).isdigit()
                and params.get("p") == [str(row["aw_product_id"])])
    if p.path == "/cread.php":
        return (params.get("awinaffid") == [PUBLISHER]
                and params.get("awinmid") == [str(row.get("merchant_id"))]
                and params.get("ued") == [row.get("merchant_deep_link", "")])
    return False


def collect(feed, *, now=None, reader=read, limit=50, fallback=None, photo_root=None, members=None):
    """Use a bounded number of current merchant pages, never feed metadata alone."""
    if not 1 <= limit <= 100:
        raise ValueError("INVALID_LIMIT")
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    found, counters, robots = {}, {"checked": 0, "eligible": 0, "blocked": 0}, {}
    reasons = Counter()
    fallback_errors = Counter()
    fallback_attempts = 0
    fallback_successes = 0
    diagnostics = Counter()
    with Path(feed).open("r", encoding="utf-8-sig", newline="") as stream:
        from .verified_product_media import sales_price_rank, seasonal_rank
        # Interleave merchants within each price band so one retailer cannot
        # consume the entire independent verification budget.
        from collections import deque
        groups = {}
        seen_rows = set()
        for row in csv.DictReader(stream):
            if row.get("currency") != "CHF" or (row.get("in_stock") or "").lower() not in {"1", "true", "yes"}:
                continue
            # Identical feed copies must not exhaust the independent check
            # budget. Preserve conflicting price/URL records for validation.
            signature = tuple(row.get(k, "") for k in (
                "merchant_id", "aw_product_id", "search_price", "merchant_deep_link",
                "aw_deep_link", "feed_retrieved_at", "last_updated"))
            if signature in seen_rows:
                diagnostics["duplicate_feed_rows_skipped"] += 1
                continue
            seen_rows.add(signature)
            # Spend the bounded merchant-check budget on exact Awin photo
            # candidates first, without dropping any valid CHF offer. This is a
            # priority only: price, delivery, attribution and image rights are
            # still independently verified below.
            photo_candidate = bool(photo_root is not None and members
                and row.get("dealradar_image_source") == "authenticated_awin_datafeed"
                and str(row.get("merchant_id", "")) in members
                and row.get("merchant_image_url"))
            band = (int(not photo_candidate), sales_price_rank(row), seasonal_rank(row, now))
            groups.setdefault(band, {}).setdefault(str(row.get("merchant_id", "")), deque()).append(row)
        checkout = None
        def diversified():
            for band in sorted(groups):
                queues = list(groups[band].values())
                for queue in queues:
                    if len(queue) > limit:
                        queue.rotate(-((now.toordinal() * 24 + now.hour) * limit % len(queue)))
                while queues:
                    for q in queues:
                        yield q.popleft()
                    queues = [q for q in queues if q]
        for row in diversified():
            if counters["checked"] >= limit:
                break
            if row.get("currency") != "CHF" or (row.get("in_stock") or "").lower() not in {"1", "true", "yes"}:
                continue
            counters["checked"] += 1
            key = str(row.get("merchant_id", "")) + ":" + str(row.get("aw_product_id", ""))
            url = row.get("merchant_deep_link", "")
            try:
                parsed = urlsplit(url or "")
                valid = parsed.hostname and valid_url(url) and _affiliate_from_feed(row)
            except (ValueError, TypeError, AttributeError):
                valid = False
            if (not valid
                    or not row.get("aw_product_id") or not row.get("merchant_id")):
                counters["blocked"] += 1
                reasons["INVALID_URL_OR_AFFILIATE_ID"] += 1
                continue
            try:
                _fresh(row, now)
                feed_price = Decimal(row["search_price"])
                if not feed_price.is_finite() or feed_price <= 0:
                    raise ValueError("INVALID_FEED_PRICE")
                host = parsed.hostname
                if host not in robots:
                    rules = RobotFileParser()
                    rules.parse(reader("https://" + host + "/robots.txt", {host}).splitlines())
                    robots[host] = rules
                rules = robots[host]
                if not rules.can_fetch("DealRadarProductResearch", url):
                    raise ValueError("ROBOTS_DISALLOWED")
                allowed = lambda u: rules.can_fetch("DealRadarProductResearch", u)
                html = reader(url, {host}, allowed)
                diagnostics["direct_merchant_pages_read"] += 1
                if "application/ld+json" in html.lower():
                    diagnostics["pages_with_jsonld"] += 1
                else:
                    diagnostics["pages_without_jsonld"] += 1
                products = extract(html, url)
                if products and "itemscope" in html.lower() and "itemtype" in html.lower():
                    diagnostics["pages_with_supported_html_microdata"] += 1
                if products:
                    diagnostics["pages_with_exact_chf_instock_structured_offer"] += 1
                if not products and host == "ai-eyewear.ch" and str(row.get("merchant_id")) == "132251":
                    # The joined advertiser's official product checkout is
                    # first-party, independently fetched, and robots-checked.
                    if allowed(PURCHASE_PAGE):
                        diagnostics["retailer_firstparty_checks"] += 1
                        if checkout is None:
                            checkout = html if url == PURCHASE_PAGE else reader(PURCHASE_PAGE, {host}, allowed)
                        products = extract_firstparty(
                            checkout, merchant_id=row["merchant_id"],
                            title=row.get("product_name", ""), target_url=url)
                        if products:
                            diagnostics["retailer_firstparty_proofs"] += 1
                if not products and "application/ld+json" in html.lower():
                    diagnostics["jsonld_present_but_no_exact_chf_instock_product"] += 1
                    diagnostics["schema_stage_" + diagnose(html, url)] += 1
                def matching(items):
                    return [p for p in items if p.get("price") is not None
                            and Decimal(str(p["price"])) == feed_price
                            and p.get("swiss_delivery_hint") is True
                            and p.get("in_stock") is True]
                exact = matching(products)
                # A rendered page may expose JSON-LD absent from the static HTML.
                # Do not bypass a robots rejection, a blocked direct fetch, or
                # the same exact CHF price / CH delivery proof requirements.
                if not exact and fallback is not None and fallback.enabled():
                    fallback_attempts += 1
                    try:
                        rendered = extract(fallback(url, {host}, allowed), url)
                        if rendered:
                            products = rendered
                            exact = matching(products)
                            fallback_successes += int(bool(exact))
                    except (ValueError, OSError, TypeError) as exc:
                        error = str(exc)
                        if not error.startswith("FIRECRAWL_"):
                            error = "FIRECRAWL_UNEXPECTED_FAILURE"
                        fallback_errors[error] += 1
                        if error in {"FIRECRAWL_DAILY_QUOTA_EXHAUSTED", "FIRECRAWL_AUTHORIZATION_FAILED",
                                     "FIRECRAWL_PROVIDER_CREDITS_EXHAUSTED", "FIRECRAWL_PROVIDER_RATE_LIMITED"}:
                            # Continue direct evidence checks without repeated
                            # quota/auth attempts for every remaining product.
                            fallback = None
                if not products:
                    raise ValueError("NO_STRUCTURED_CHF_IN_STOCK_OFFER")
                if not any(Decimal(str(p["price"])) == feed_price for p in products):
                    raise ValueError("LIVE_PRICE_MISMATCH")
                if not exact:
                    raise ValueError("CH_DELIVERY_NOT_PROVEN")
                if len(exact) != 1 or key in found:
                    raise ValueError("NO_UNIQUE_LIVE_CH_OFFER")
                checked = now.isoformat()
                found[key] = {
                    "merchant_id": row["merchant_id"], "aw_product_id": row["aw_product_id"],
                    "price": str(feed_price), "product_url": url,
                    "affiliate_url": row["aw_deep_link"], "image_url": row.get("merchant_image_url", ""),
                    "checked_at": checked, "price_evidence": ("live_firstparty_ch_retailer_checkout_exact_price" if exact[0].get("merchant_proof_source") else "live_merchant_structured_product_exact_price"),
                    "delivery_evidence": ("live_firstparty_ch_retailer_shipping_policy" if exact[0].get("merchant_proof_source") else "live_merchant_structured_shipping_to_CH"),
                    "affiliate_evidence": "official_awin_feed_publisher_and_merchant_match",
                    "rights_evidence": "original_typography_no_third_party_assets",
                    "visual_mode": "original_typography", "swiss_delivery": True
                }
                if photo_root is not None and members:
                    from .awin_image_rights import bind_photo
                    from PIL import Image
                    from http.client import HTTPException
                    try:
                        photo = bind_photo(row, photo_root, members)
                        if photo:
                            found[key].update(photo)
                            diagnostics["awin_feed_photo_rights_verified"] += 1
                    except (ValueError, OSError, TypeError, KeyError, SyntaxError, Image.DecompressionBombError, HTTPException):
                        diagnostics["awin_feed_photo_unavailable"] += 1
                counters["eligible"] += 1
            except (ValueError, OSError, KeyError, InvalidOperation, TypeError) as exc:
                counters["blocked"] += 1
                allowed = {"STALE_FEED", "INVALID_FEED_TIMESTAMP", "INVALID_FEED_PRICE", "ROBOTS_DISALLOWED", "NO_STRUCTURED_CHF_IN_STOCK_OFFER", "LIVE_PRICE_MISMATCH", "CH_DELIVERY_NOT_PROVEN", "NO_UNIQUE_LIVE_CH_OFFER", "HOST_NOT_AUTHORIZED"}
                reason = str(exc) if isinstance(exc, ValueError) and str(exc) in allowed else type(exc).__name__
                reasons[reason] += 1
            if counters["checked"] < limit:
                time.sleep(0.5)
    counters["blocked_reasons"] = dict(reasons)
    counters["firecrawl_attempts"] = fallback_attempts
    counters["firecrawl_approved"] = fallback_successes
    counters["firecrawl_failures"] = dict(fallback_errors)
    counters["merchant_evidence_diagnostics"] = dict(diagnostics)
    return counters, found


def _bounded_firecrawl_daily_limit(raw):
    """Bad configuration must never disclose credentials or stop free checks."""
    # This setting is a count, never a token or arbitrary GitHub variable.
    if not isinstance(raw, str) or raw not in {"0", "1"}:
        return 0
    return int(raw)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--feed", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    try:
        daily_quota = _bounded_firecrawl_daily_limit(os.getenv("FIRECRAWL_DAILY_MAX", "0"))
        fallback = FirecrawlFallback(
            os.getenv("FIRECRAWL_MEDIA_CHECKOUT", "media-worktree"),
            limit=daily_quota,
        )
        from .awin_image_rights import joined_ids
        output = Path(args.out)
        counters, proofs = collect(args.feed, fallback=fallback, limit=100, photo_root=output.parent,
                                   members=joined_ids(output.parent / "awin-merchants.json"))
        output.parent.mkdir(parents=True, exist_ok=True)
        # The complete content is private and only used within the current runner.
        output.write_text(json.dumps(proofs), encoding="utf-8")
        output.chmod(0o600)
        checked = Path(str(output) + ".checked")
        checked.unlink(missing_ok=True)
        if counters["checked"] > 0:
            checked.touch(mode=0o600)
        print(json.dumps({"status": "EVIDENCE_COLLECTED", **counters}))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "EVIDENCE_COLLECTION_BLOCKED", "error_type": type(exc).__name__}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
