"""Per-channel Awin click references for verified retailer links and sales.
Only first-party link attribution: not impression, click, or purchase proof.
"""
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import parse_qs, parse_qsl, urlencode, urlsplit, urlunsplit

PUBLISHER = "3142204"
CODES = {"dy3ko4nveu0o": "p", "erco227": "s"}
OFFER_ID = re.compile(r"^[0-9a-f]{24}$")
REF = re.compile(r"^dr_([ps])_([0-9a-f]{24})$")


def reference(offer_id, channel):
    if channel not in CODES or not isinstance(offer_id, str) or not OFFER_ID.fullmatch(offer_id):
        raise ValueError("INVALID_CLICKREF_SOURCE")
    return "dr_" + CODES[channel] + "_" + offer_id


def parse_reference(value):
    if not isinstance(value, str):
        return None
    match = REF.fullmatch(value)
    if not match:
        return None
    return {"channel": "dy3ko4nveu0o" if match.group(1) == "p" else "erco227",
            "offer_id": match.group(2)}


def tagged_link(base, offer_id, channel):
    """Append documented clickref only to a publisher-validated Awin cread link."""
    ref = reference(offer_id, channel)
    if not isinstance(base, str) or len(base) > 1800:
        raise ValueError("INVALID_AWIN_URL")
    parts = urlsplit(base)
    if (parts.scheme != "https" or parts.hostname not in ("www.awin1.com", "awin1.com")
            or parts.path not in ("/cread.php", "/pclick.php") or parts.username or parts.password
            or parts.port not in (None, 443) or parts.fragment):
        raise ValueError("INVALID_AWIN_URL")
    q = parse_qs(parts.query, keep_blank_values=True)
    if parts.path == "/pclick.php":
        if (q.get("a") != [PUBLISHER] or "clickref" in q or "clickref2" in q
                or any(len(q.get(k, [])) != 1 or not re.fullmatch(r"[1-9][0-9]{0,23}", q[k][0]) for k in ("m", "p"))):
            raise ValueError("INVALID_AWIN_URL")
        return base + "&clickref=" + ref
    if (q.get("awinaffid") != [PUBLISHER]
            or len(q.get("awinmid", [])) != 1
            or not re.fullmatch(r"[1-9][0-9]{0,11}", q["awinmid"][0])
            or len(q.get("ued", [])) != 1
            or len(q["ued"][0]) > 2000
            or urlsplit(q["ued"][0]).scheme != "https"
            or not urlsplit(q["ued"][0]).hostname
            or "clickref" in q or "clickref2" in q):
        raise ValueError("INVALID_AWIN_URL")
    return urlunsplit((parts.scheme, parts.netloc, parts.path,
                       urlencode([*parse_qsl(parts.query, keep_blank_values=True), ("clickref", ref)]),
                       ""))


def real_attribution(rows, catalog):
    """Only Awin-reported transactions with exact published clickref qualify.

    Historical/raw transaction data remain private; only counts are returned.
    A clickref identifies the source landing-link variant, not a TikTok view.
    """
    if not isinstance(rows, list) or not isinstance(catalog, list):
        raise ValueError("INVALID_ATTRIBUTION_SOURCE")
    valid = {}
    for offer in catalog:
        if not isinstance(offer, dict) or not OFFER_ID.fullmatch(str(offer.get("id", ""))):
            continue
        url = offer.get("affiliate_url")
        try:
            # Build exact published references via the same strict validator.
            for channel in CODES:
                tagged_link(url, offer["id"], channel)
        except ValueError:
            continue
        advertiser = parse_qs(urlsplit(url).query)["m" if urlsplit(url).path == "/pclick.php" else "awinmid"][0]
        for channel in CODES:
            valid[reference(offer["id"], channel)] = (offer["id"], advertiser, channel)
    tracked = set()
    approved = set()
    channel_counts = {channel: 0 for channel in CODES}
    channel_approved_counts = {channel: 0 for channel in CODES}
    channel_commission = {channel: {"pending": Decimal("0"), "approved": Decimal("0")} for channel in CODES}
    offer_counts = {}
    offer_approved_counts = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("INVALID_TRANSACTION_RECORD")
        clickref = row.get("clickRef")
        item = valid.get(clickref) if isinstance(clickref, str) else None
        if item is None:
            continue
        offer_id, advertiser, channel = item
        amount = row.get("commissionAmount")
        if (str(row.get("advertiserId", "")) != advertiser
                or str(row.get("type", "")).lower() not in {"sale", "mobile sale"}
                or str(row.get("commissionStatus", "")).lower() not in {"pending", "approved"}
                or not isinstance(amount, dict) or amount.get("currency") != "CHF"):
            continue
        transaction_id = row.get("id")
        if not isinstance(transaction_id, (int, str)) or not str(transaction_id).strip():
            continue
        key = str(transaction_id)
        if key in tracked:
            continue
        status = str(row.get("commissionStatus", "")).lower()
        try:
            value = Decimal(str(amount.get("amount")))
            if not value.is_finite() or value < 0:
                continue
        except InvalidOperation:
            continue
        tracked.add(key)
        channel_counts[channel] += 1
        offer_counts[offer_id] = offer_counts.get(offer_id, 0) + 1
        channel_commission[channel][status] += value
        if status == "approved" and value > 0:
            channel_approved_counts[channel] += 1
            approved.add(key)
            offer_approved_counts[offer_id] = offer_approved_counts.get(offer_id, 0) + 1
    return {"attributed_chf_transactions": len(tracked),
            "attributed_approved_chf_transactions": len(approved),
            "channel_attributed_transactions": channel_counts,
            "channel_approved_transactions": channel_approved_counts,
            "channel_commission_chf": {ch: {status: str(amount) for status, amount in values.items()} for ch, values in channel_commission.items()},
            "offer_attributed_chf_transactions": offer_counts,
            "offer_attributed_approved_chf_transactions": offer_approved_counts}
