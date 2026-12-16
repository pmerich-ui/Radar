"""Strict current product evidence from merchant JSON-LD.

This extractor is deliberately conservative: Awin feed values are not treated
as independent merchant price, inventory, or Swiss-shipping confirmation.
"""
from html.parser import HTMLParser
from decimal import Decimal, InvalidOperation
import json
from urllib.parse import urljoin, urlsplit, parse_qsl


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


_TRACKING_QUERY_KEYS = frozenset({
    "gclid", "fbclid", "gbraid", "wbraid", "mc_cid", "mc_eid", "awc",
})


def _semantic_query(query):
    """Ignore only known advertising click parameters, not SKU/variant selectors."""
    return sorted((k, v) for k, v in parse_qsl(query, keep_blank_values=True)
                  if not (k.lower().startswith("utm_") or k.lower() in _TRACKING_QUERY_KEYS))


def same_product(value, target):
    if not isinstance(value, str) or not value:
        return False
    a, b = urlsplit(urljoin(target, value)), urlsplit(target)
    return (a.scheme, a.netloc, a.path.rstrip("/"), _semantic_query(a.query)) == (
        b.scheme, b.netloc, b.path.rstrip("/"), _semantic_query(b.query))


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
        # Only explicit main entities, never recommendations or item lists.
        if "WebPage" in types(value.get("@type")) or "ItemPage" in types(value.get("@type")):
            yield from nodes(value.get("mainEntity", []))
        if "ProductGroup" in types(value.get("@type")):
            # Each variant still has to identify the requested URL independently.
            yield from nodes(value.get("hasVariant", []))


def _graph_index(documents, target):
    """Resolve same-document JSON-LD references only, never retrieve remote nodes."""
    index = {}
    target_url = urlsplit(target)
    for document in documents:
        for item in nodes(document):
            identifier = item.get("@id")
            if not isinstance(identifier, str) or not identifier:
                continue
            resolved = urlsplit(urljoin(target, identifier))
            # @graph IDs must describe this exact page, possibly with a
            # fragment. Remote / related-product IDs cannot be trusted.
            if ((resolved.scheme, resolved.netloc, resolved.path.rstrip("/"), resolved.query)
                    != (target_url.scheme, target_url.netloc, target_url.path.rstrip("/"), target_url.query)):
                continue
            index[identifier] = item
    return index


def _resolve(document, index):
    if not isinstance(document, dict):
        return None
    if len(document) == 1 and "@id" in document:
        return index.get(document["@id"])
    return document


def _offers(value, index=None):
    """Follow embedded offers or same-page @graph references only."""
    offers = value if isinstance(value, list) else [value]
    for offer in offers:
        actual = _resolve(offer, index or {})
        if isinstance(actual, dict):
            yield actual


def _in_stock(value):
    return (isinstance(value, str)
            and value.rstrip("/").rsplit("/", 1)[-1].rsplit("#", 1)[-1] == "InStock")


def _shipping_to_ch(offer, index=None):
    # Only explicit shippingDestination facts establish Swiss delivery.
    # A general worldwide-store claim or return region is not sufficient.
    available = False
    shipping = offer.get("shippingDetails", [])
    for detail in shipping if isinstance(shipping, list) else [shipping]:
        actual = _resolve(detail, index or {})
        if not isinstance(actual, dict):
            continue
        destination = actual.get("shippingDestination")
        for target in destination if isinstance(destination, list) else [destination]:
            value = _resolve(target, index or {})
            if (isinstance(value, dict) and actual.get("doesNotShip") not in (None, False)
                    and "CH" in countries(value.get("addressCountry"))):
                return False
            if isinstance(value, dict) and "CH" in countries(value.get("addressCountry")):
                available = True
    return available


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


def _merchant_documents(html):
    """Both Google-supported structured forms, from the same merchant response."""
    parser = StructuredData()
    parser.feed(html)
    documents = list(parser.documents)
    from .merchant_microdata import extract_microdata
    microdata = extract_microdata(html)
    if microdata:
        documents.append({"@graph": microdata})
    return documents


def diagnose(html, product_url):
    """Privacy-safe classification of why a live merchant page has no matched offer.

    No URLs, identifying product details, content, or prices leave this helper.
    This is strictly diagnostic; it never approves or replaces an Offer.
    """
    documents = _merchant_documents(html)
    graph = _graph_index(documents, product_url)
    products = [item for doc in documents for item in nodes(doc)
                if "Product" in types(item.get("@type", []))]
    if not products:
        return "NO_PRODUCT_NODE"
    seen_identity = False
    seen_offer = False
    seen_stock = False
    seen_chf_price = False
    for product in products:
        identity = _product_url(product)
        for offer in _offers(product.get("offers", []), graph):
            if "Offer" not in types(offer.get("@type", [])):
                continue
            if identity:
                if not same_product(identity, product_url):
                    continue
            elif not same_product(offer.get("url"), product_url):
                continue
            seen_identity = True
            seen_offer = True
            if not _in_stock(offer.get("availability")):
                continue
            seen_stock = True
            price = _price_evidence(offer)
            try:
                amount = Decimal(str(price))
                if amount.is_finite() and amount > 0:
                    seen_chf_price = True
            except (TypeError, ValueError, InvalidOperation):
                continue
    if not seen_identity:
        return "PRODUCT_IDENTITY_UNMATCHED"
    if not seen_offer:
        return "NO_MATCHING_OFFER"
    if not seen_stock:
        return "NO_IN_STOCK_OFFER"
    if not seen_chf_price:
        return "NO_VALID_CHF_OFFER_PRICE"
    return "OFFER_STRUCTURE_MATCHED"


def extract(html, product_url):
    documents = _merchant_documents(html)
    results = []
    graph = _graph_index(documents, product_url)
    for document in documents:
        for product in nodes(document):
            if "Product" not in types(product.get("@type", [])):
                continue
            identified = _product_url(product)
            # Some merchants identify a product only through its Offer.url.
            # Accept this ONLY if Product itself has no conflicting identity,
            # and the offer URL is the exact requested product URL.
            for offer in _offers(product.get("offers", []), graph):
                if "Offer" not in types(offer.get("@type")):
                    continue
                if identified:
                    if not same_product(identified, product_url):
                        continue
                elif not same_product(offer.get("url"), product_url):
                    continue
                if offer.get("url") and not same_product(offer["url"], product_url):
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
                    "swiss_delivery_hint": _shipping_to_ch(offer, graph),
                    "rights_verified": False, "affiliate_verified": False,
                })
    return results
