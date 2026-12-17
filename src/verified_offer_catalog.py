"""Fail-closed bridge from a current Awin feed and independent private product evidence to public website catalogs.

Clear both catalogs only after a completed empty recheck. No private manifests,
credentials, evidence texts, product photos or raw feeds are ever published.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit

from .product_campaign import validate
from .awin_clickref_attribution import tagged_link

MAX_ITEMS = 100
MAX_FEED_AGE = timedelta(hours=6)


def _when(value):
    if not isinstance(value, str):
        raise ValueError("INVALID_TIMESTAMP")
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("NAIVE_TIMESTAMP")
    return stamp.astimezone(timezone.utc)


def _chf(value):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("INVALID_PRICE") from None
    if not result.is_finite() or result <= 0 or result > 100000:
        raise ValueError("INVALID_PRICE")
    return result


def _proof_matches(row, proof, now, root):
    from .merchant_evidence_builder import _affiliate_from_feed
    if (not isinstance(proof, dict) or not _affiliate_from_feed(row)
            or str(row.get("merchant_id")) != str(proof.get("merchant_id"))
            or str(row.get("aw_product_id")) != str(proof.get("aw_product_id"))
            or row.get("currency") != "CHF"
            or (row.get("in_stock") or "").lower() not in {"1", "yes", "true"}):
        raise ValueError("INVALID_FEED_JOIN")
    if (_chf(row.get("search_price")) != _chf(proof.get("price"))
            or row.get("aw_deep_link") != proof.get("affiliate_url")
            or row.get("merchant_deep_link") != proof.get("product_url")
            or row.get("merchant_image_url") != proof.get("image_url")):
        raise ValueError("EVIDENCE_MISMATCH")
    if not row.get("product_name") or not row.get("merchant_name"):
        raise ValueError("PRODUCT_IDENTITY_MISSING")
    feed_time = _when(row.get("feed_retrieved_at") or row.get("last_updated"))
    if not timedelta(0) <= now - feed_time <= MAX_FEED_AGE:
        raise ValueError("STALE_FEED")
    brief = dict(proof, title=row["product_name"], merchant=row["merchant_name"], currency="CHF")
    validate(brief, root, now)
    if urlsplit(brief["affiliate_url"]).hostname not in {"awin1.com", "www.awin1.com"}:
        raise ValueError("INVALID_AFFILIATE_HOST")
    return brief, feed_time


def select_verified(feed, proofs, *, now=None, limit=MAX_ITEMS):
    """Only exact feed+proof joins enter public catalogs; output has no private evidence."""
    if not 1 <= limit <= MAX_ITEMS:
        raise ValueError("INVALID_LIMIT")
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    feed, proofs = Path(feed), Path(proofs)
    documents = json.loads(proofs.read_text(encoding="utf-8"))
    if not isinstance(documents, dict) or len(documents) > 100000:
        raise ValueError("INVALID_PROOFS")
    import gzip
    opener = gzip.open if feed.suffix == ".gz" else open
    with opener(feed, "rt", encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) > 3000000:
        raise ValueError("FEED_ROW_LIMIT")
    by_product = {}
    for row in rows:
        k = str(row.get("aw_product_id") or "")
        if k:
            by_product[k] = by_product.get(k, 0) + 1
    doc_offers, site_offers, seen = [], [], set()
    for row in rows:
        if len(doc_offers) >= limit:
            break
        product_id = str(row.get("aw_product_id") or "")
        merchant_id = str(row.get("merchant_id") or "")
        if not product_id or not merchant_id:
            continue
        key = merchant_id + ":" + product_id
        proof = documents.get(key)
        # Legacy product-only evidence is accepted ONLY when unambiguous.
        if proof is None and by_product.get(product_id) == 1:
            proof = documents.get(product_id)
        if proof is None:
            continue
        try:
            brief, updated = _proof_matches(row, proof, now, proofs.parent)
        except (ValueError, KeyError, TypeError, OSError):
            continue
        url = brief["affiliate_url"]
        if url in seen:
            continue
        seen.add(url)
        checked = _when(brief["checked_at"])
        expires = min(updated + MAX_FEED_AGE, checked + timedelta(hours=24))
        if expires <= now:
            continue
        identifier = hashlib.sha256(key.encode()).hexdigest()[:24]
        visual_mode = brief.get("visual_mode")
        # No third-party image is loaded for original-typography creatives.
        image_url = brief["image_url"] if visual_mode not in ("original_typography", "awin_feed_photo") else ""
        price = float(_chf(brief["price"]))
        doc_offers.append({
            "id": identifier, "name": brief["title"], "merchant": brief["merchant"],
            "affiliate_url": url, "image_url": image_url,
            "currency": "CHF", "price": price, "available": True,
            "checked_at": checked.isoformat(), "expires_at": expires.isoformat()
        })
        offer = {
            "id": identifier, "title": brief["title"], "merchant": brief["merchant"],
            "url": url, "status": "verified", "affiliate": True,
            "evidence_url": brief["product_url"],
            "price_chf": price, "verified_at": checked.isoformat(),
            "valid_until": expires.isoformat()
        }
        # Publisher-authenticated Awin URL: per-channel clickref changes
        # attribution only, never the merchant destination or price.
        # Unsupported feed-link types remain untagged and must not be
        # represented as channel-attributed transactions.
        try:
            offer["channel_links"] = {
                "dy3ko4nveu0o": tagged_link(url, identifier, "dy3ko4nveu0o"),
                "erco227": tagged_link(url, identifier, "erco227"),
            }
        except ValueError:
            pass
        shipping = brief.get("shipping_chf")
        if shipping is not None:
            try:
                cost = Decimal(str(shipping))
                if cost.is_finite() and 0 <= cost <= 10000:
                    offer["shipping_chf"] = float(cost)
            except (ValueError, InvalidOperation):
                pass
        site_offers.append(offer)
    return doc_offers, site_offers


def _atomic_json(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                         suffix=".tmp", delete=False) as handle:
            tmp = Path(handle.name)
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        tmp.replace(path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def run(feed, evidence, docs_out, site_out, *, now=None):
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if not Path(feed).is_file() or not Path(evidence).is_file():
        return {"status": "VERIFIED_INPUT_UNAVAILABLE", "published": 0}
    docs, site = select_verified(feed, evidence, now=now)
    if not docs and not Path(str(evidence) + ".checked").is_file():
        return {"status": "NO_VERIFIED_PRODUCTS", "published": 0}
    _atomic_json(docs_out, docs)
    _atomic_json(site_out, {
        "version": 1, "last_updated": now.isoformat(),
        "disclosure": "Werbung · Affiliate-Links. Bei einem Kauf kann eine Provision entstehen.",
        "offers": site
    })
    return {"status": "VERIFIED_CATALOG_READY", "published": len(docs)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--feed", required=True)
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--docs-out", required=True)
    parser.add_argument("--site-out", required=True)
    args = parser.parse_args()
    try:
        result = run(args.feed, args.evidence, args.docs_out, args.site_out)
        print(json.dumps(result))
        return 0 if result["status"] == "VERIFIED_CATALOG_READY" else 1
    except Exception as exc:
        print(json.dumps({"status": "CATALOG_BLOCKED", "error_type": type(exc).__name__}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
