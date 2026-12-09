"""Extract product evidence from authorized merchant HTML, without inventing rights."""
from html.parser import HTMLParser
from decimal import Decimal, InvalidOperation
import json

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
            if "Product" not in ([kinds] if isinstance(kinds, str) else kinds or []):
                continue
            if product.get("url") != product_url:
                continue
            offers = product.get("offers", [])
            for offer in offers if isinstance(offers, list) else [offers]:
                if not isinstance(offer, dict) or offer.get("priceCurrency") != "CHF":
                    continue
                if offer.get("@type") != "Offer" or offer.get("availability") not in ("https://schema.org/InStock", "http://schema.org/InStock"):
                    continue
                try:
                    price = Decimal(str(offer.get("price")))
                    if not price.is_finite() or price <= 0:
                        continue
                except InvalidOperation:
                    continue
                shipping = offer.get("shippingDetails", [])
                shipping = shipping if isinstance(shipping, list) else [shipping]
                swiss = any(isinstance(s, dict) and isinstance(s.get("shippingDestination"), dict) and s["shippingDestination"].get("addressCountry") == "CH" for s in shipping)
                results.append({"title":product.get("name"), "price":str(price), "currency":"CHF",
                    "image":product.get("image"), "product_url":product_url,
                    "in_stock":True, "swiss_delivery_hint":swiss,
                    "rights_verified":False, "affiliate_verified":False})
    return results
