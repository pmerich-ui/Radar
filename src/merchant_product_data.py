"""Strict current product evidence from merchant JSON-LD.

This extractor is deliberately conservative: Awin feed values are not treated
as independent merchant price, inventory, or Swiss-shipping confirmation.
"""
from html.parser import HTMLParser
from decimal import Decimal, InvalidOperation
import json
from urllib.parse import urljoin, urlsplit


def types(value):
    return {str(v).rstrip("/").rsplit("/", 1)[-1].rsplit("#", 1)[-1]
            for v in (value if isinstance(value, list) else [value])}


def countries(value):
    if isinstance(value, list):
        result = set()
        for item in value:
            result.update(countries(item))
        return result
    if isinstance(value, dict):
        return countries(value.get("addressCountry", value.get("identifier", "")))
    if isinstance(value, str):
        return {value.strip().upper()}
    return set()


def same_product(value, target):
    if not isinstance(value, str) or not value:
        return False
    a, b = urlsplit(urljoin(target, value)), urlsplit(target)
    return (a.scheme, a.netloc, a.path.rstrip("/"), a.query) == (
        b.scheme, b.netloc, b.path.rstrip("/"), b.query)


class StructuredData(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.parts = []
        self.documents = []

    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("type", "").lower().split(";")[0].strip() == "application/ld+json":
            self.active = True
            self.parts = []

    def handle_data(self, data):
        if self.active:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self.active:
            self.active = False
            try:
                self.documents.append(json.loads("".join(self.parts)))
            except ValueError:
                pass


def nodes(value):
    if isinstance(value, list):
        for item in value:
            yield from nodes(item)
    elif isinstance(value, dict):
        yield value
        yield from nodes(value.get("@graph", []))


def _offers(value):
    """Follow embedded offers and @graph references but never resolve remote URLs."""
    offers = value if isinstance(value, list) else [value]
    for offer in offers:
        if isinstance(offer, dict):
            yield offer


def _in_stock(value):
    return (isinstance(value, str)
            and value.rstrip("/").rsplit("/", 1)[-1].rsplit("#", 1)[-1] == "InStock")


def _shipping_to_ch(offer):
    shipping = offer.get("shippingDetails", [])
    for detail in shipping if isinstance(shipping, list) else [shipping]:
        if not isinstance(detail, dict):
            continue
        destination = detail.get("shippingDestination")
        for target in destination if isinstance(destination, list) else [destination]:
            if isinstance(target, dict) and "CH" in countries(target.get("addressCountry")):
                return True
    return False


def _product_url(product):
    """Use an explicit product identifier; never infer from unrelated page cards."""
    if "url" in product:
        return product["url"]
    page = product.get("mainEntityOfPage")
    if isinstance(page, str):
        return page
    if isinstance(page, dict):
        return page.get("@id") or page.get("url")
    return product.get("@id")


def _price_evidence(offer):
    """A live offer may put the CHF price in UnitPriceSpecification."""
    if "price" in offer:
        if offer.get("priceCurrency") != "CHF":
            return None
        return offer["price"]
    spec = offer.get("priceSpecification", [])
    specs = spec if isinstance(spec, list) else [spec]
    values = []
    for item in specs:
        if not isinstance(item, dict) or item.get("priceCurrency") != "CHF":
            continue
        if not ({"PriceSpecification", "UnitPriceSpecification"} & types(item.get("@type", []))):
            continue
        if "price" in item:
            values.append(item["price"])
    # Ambiguous price specifications must not select a possibly stale rate.
    if len(values) != 1:
        return None
    return values[0]


def extract(html, product_url):
    parser = StructuredData()
    parser.feed(html)
    results = []
    for document in parser.documents:
        for product in nodes(document):
            if "Product" not in types(product.get("@type", [])):
                continue
            if not same_product(_product_url(product), product_url):
                continue
            for offer in _offers(product.get("offers", [])):
                if "Offer" not in types(offer.get("@type")):
                    continue
                if not _in_stock(offer.get("availability")):
                    continue
                try:
                    price = Decimal(str(_price_evidence(offer)))
                    if not price.is_finite() or price <= 0:
                        continue
                except (InvalidOperation, ValueError, TypeError):
                    continue
                results.append({
                    "title": product.get("name"), "price": str(price),
                    "currency": "CHF", "image": product.get("image"),
                    "product_url": product_url, "in_stock": True,
                    "swiss_delivery_hint": _shipping_to_ch(offer),
                    "rights_verified": False, "affiliate_verified": False,
                })
    return results
