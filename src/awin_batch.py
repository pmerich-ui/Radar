"""Normalize private Awin feed candidates; never authorize publication."""
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
import re

def normalize(rows, joined, limit=500):
    if not 1 <= limit <= 500:
        raise ValueError("INVALID_LIMIT")
    candidates = {}
    scanned = rejected = duplicates = 0
    for row in rows:
        scanned += 1
        try:
            merchant = row.get("merchant_id", "").strip()
            product = (row.get("merchant_product_id") or row.get("aw_product_id") or "").strip()
            name = "".join(c for c in row.get("product_name", "") if c.isprintable()).strip()[:160]
            price = Decimal(row.get("search_price", ""))
            link = row.get("aw_deep_link", "")
            p = urlsplit(link)
            if (merchant not in joined or not re.fullmatch(r"[0-9]{1,20}", merchant)
                or not product or len(product) > 200 or not name
                or row.get("currency", "").strip().upper() != "CHF"
                or not price.is_finite() or not Decimal("0") < price <= Decimal("1000000")
                or price != price.quantize(Decimal("0.01"))
                or any(ord(c) <= 32 or ord(c) == 127 for c in link)
                or p.scheme != "https" or p.hostname not in {"awin1.com", "www.awin1.com"}
                or p.username is not None or p.password is not None or p.port not in (None,443)
                or p.fragment):
                raise ValueError()
        except (ValueError, TypeError, AttributeError, InvalidOperation):
            rejected += 1
            continue
        key = (merchant, product)
        if key in candidates:
            duplicates += 1
            continue
        if len(candidates) < limit:
            candidates[key] = dict(merchant_id=merchant, product_id=product,
                product_name=name, price_chf=format(price, ".2f"), product_url=link,
                status="CANDIDATE_UNVERIFIED", merchant_approved=True,
                swiss_delivery_verified=None, discount_verified=None,
                image_rights_verified=None, needs_price_verification=True)
    return {"candidates": list(candidates.values()), "rows_scanned": scanned,
            "rejected": rejected, "retained_duplicates": duplicates,
            "publishable_deals": 0}
