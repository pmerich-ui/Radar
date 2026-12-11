"""Extract product evidence from authorized merchant HTML, without inventing rights."""
from html.parser import HTMLParser
from decimal import Decimal, InvalidOperation
import json
from urllib.parse import urljoin, urlsplit

def types(value):
    return {str(v).rsplit('/', 1)[-1] for v in (value if isinstance(value, list) else [value])}

def countries(value):
    if isinstance(value, list):
        return set().union(*(countries(v) for v in value))
    if isinstance(value, dict):
        return countries(value.get('addressCountry', value.get('identifier', '')))
    return {value.upper()} if isinstance(value, str) else set()

def same_product(value, target):
    if not isinstance(value, str) or not value:
        return False
    a, b = urlsplit(urljoin(target, value)), urlsplit(target)
    return (a.scheme, a.netloc, a.path.rstrip('/'), a.query) == (b.scheme, b.netloc, b.path.rstrip('/'), b.query)


class StructuredData(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.parts = []
        self.documents = []
    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("type") == "application/ld+json":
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

def extract(html, product_url):
    parser = StructuredData()
    parser.feed(html)
    results = []
    for document in parser.documents:
        for product in nodes(document):
            kinds = product.get("@type", [])
            if "Product" not in types(kinds):
                continue
            if not same_product(product.get("url"), product_url):
                continue
            offers = product.get("offers", [])
            for offer in offers if isinstance(offers, list) else [offers]:
                if not isinstance(offer, dict) or offer.get("priceCurrency") != "CHF":
                    continue
                if "Offer" not in types(offer.get("@type")) or offer.get("availability") not in ("https://schema.org/InStock", "http://schema.org/InStock", "InStock"):
                    continue
                try:
                    price = Decimal(str(offer.get("price")))
                    if not price.is_finite() or price <= 0:
                        continue
                except InvalidOperation:
                    continue
                shipping = offer.get("shippingDetails", [])
                shipping = shipping if isinstance(shipping, list) else [shipping]
                swiss = any(isinstance(s, dict) and isinstance(s.get("shippingDestination"), dict) and "CH" in countries(s["shippingDestination"].get("addressCountry")) for s in shipping)
                results.append({"title":product.get("name"), "price":str(price), "currency":"CHF",
                    "image":product.get("image"), "product_url":product_url,
                    "in_stock":True, "swiss_delivery_hint":swiss,
                    "rights_verified":False, "affiliate_verified":False})
    return results
