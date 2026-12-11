"""Per-channel Awin click references for verified retailer links and sales.
Only first-party link attribution: not impression, click, or purchase proof.
"""
import re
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
            or parts.path != "/cread.php" or parts.username or parts.password
            or parts.port not in (None, 443) or parts.fragment):
        raise ValueError("INVALID_AWIN_URL")
    q = parse_qs(parts.query, keep_blank_values=True)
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
