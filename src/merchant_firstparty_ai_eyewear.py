"""First-party current merchant checkout evidence for joined Awin partner 132251.

One exact product only: Even G2 Smart Glasses without prescription/options.
Prices, stock and CH delivery are re-read from the merchant's own official
purchase page each run, not hard-coded or inferred from the Awin feed.
"""
from decimal import Decimal
from html.parser import HTMLParser
import re
from urllib.parse import urlsplit

MERCHANT_ID = "132251"
HOST = "ai-eyewear.ch"
PURCHASE_PAGE = "https://ai-eyewear.ch/even-g2-kaufen/"
PRODUCT_TITLES = frozenset({
    "even g2 smart glasses", "even realities g2 smart glasses",
    "even g2 smart glasses schweiz", "even realities g2 smart glasses schweiz",
})


class Visible(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.hidden:
            self.hidden -= 1

    def handle_data(self, value):
        if not self.hidden and value.strip():
            self.parts.append(value.strip())

    def visible(self, html):
        self.feed(html)
        return re.sub(r"\s+", " ", " ".join(self.parts))


def _allowed(url, title, merchant_id):
    if str(merchant_id) != MERCHANT_ID or not isinstance(title, str):
        return False
    normal = re.sub(r"\s+", " ", title.strip().lower())
    if normal not in PRODUCT_TITLES:
        return False
    try:
        p = urlsplit(url)
    except (ValueError, TypeError):
        return False
    return (p.scheme == "https" and p.hostname == HOST and not p.username
            and not p.password and p.port in (None, 443)
            and p.path.rstrip("/") in ("", "/even-g2-kaufen")
            and not p.query)


def extract_firstparty(html, *, merchant_id, title, target_url):
    """Return a Product-like offer only if all independent facts are explicit."""
    if not _allowed(target_url, title, merchant_id) or not isinstance(html, str):
        return []
    text = Visible().visible(html)
    lower = text.lower()
    if not ("even g2" in lower and "form & farbe" in lower
            and "warum beim schweizer partner" in lower):
        return []
    section = lower.split("form & farbe", 1)[1].split("warum beim schweizer partner", 1)[0]
    if len(section) > 6000 or not re.search(r"\ban lager\b", section):
        return []
    if re.search(r"\b(?:ausverkauft|nicht lieferbar|nicht an lager)\b", section):
        return []
    prices = re.findall(r"\bchf\s*(\d{1,5})(?:[.,](\d{2}))?\b", section)
    # A single current price for this named base product; do not select a
    # price among bundles, add-ons or personally configured options.
    values = {Decimal(main + "." + (cents or "00")) for main, cents in prices}
    if len(values) != 1 or next(iter(values)) <= 0:
        return []
    shipping = bool(re.search(
        r"(?:wir liefern|versand|lieferung)\s+(?:in|in die|innerhalb|in der|schweizweit)"
        r".{0,65}\bschweiz\b", lower
    ))
    if not shipping or re.search(r"kein versand\s+(?:in die|in der)\s+schweiz", lower):
        return []
    return [{
        "title": title, "price": str(next(iter(values))), "currency": "CHF",
        "product_url": target_url, "in_stock": True,
        "swiss_delivery_hint": True, "rights_verified": False,
        "affiliate_verified": False, "merchant_proof_source": PURCHASE_PAGE,
    }]
