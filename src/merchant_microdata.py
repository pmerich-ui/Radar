"""Extract schema.org Product/Offer microdata from a live authorized merchant page.

Only values explicitly marked with itemprop inside typed itemscope nodes qualify.
No JavaScript execution, remote references or plain-text price guesses.
"""
from html.parser import HTMLParser

VOID = {"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}
TYPES = {"Product", "Offer", "OfferShippingDetails", "DefinedRegion", "UnitPriceSpecification", "PriceSpecification"}


class _Frame:
    def __init__(self, tag, prop, item, value):
        self.tag, self.prop, self.item, self.value = tag, prop, item, value
        self.text = []


class Microdata(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.products = []

    def _value(self, attrs):
        a = dict(attrs)
        return a.get("content", a.get("href", a.get("src", a.get("value"))))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        prop = a.get("itemprop", "").strip()
        if prop and (len(prop) > 80 or " " in prop):
            prop = ""
        item = None
        if "itemscope" in a:
            raw = a.get("itemtype", "")
            typ = raw.rstrip("/").rsplit("/", 1)[-1].rsplit("#", 1)[-1]
            if typ in TYPES and (raw.startswith("https://schema.org/") or raw.startswith("http://schema.org/")):
                item = {"@type": typ}
        frame = _Frame(tag, prop, item, self._value(attrs))
        self.stack.append(frame)
        if tag in VOID:
            self._finish()

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self._finish()

    def handle_data(self, data):
        if self.stack:
            self.stack[-1].text.append(data)

    def handle_endtag(self, tag):
        # Avoid assigning values across malformed/unbalanced element trees.
        index = next((i for i in range(len(self.stack)-1, -1, -1)
                      if self.stack[i].tag == tag), None)
        if index is None:
            return
        while len(self.stack) > index:
            self._finish()

    def _finish(self):
        current = self.stack.pop()
        value = current.item if current.item is not None else current.value
        if value is None:
            value = "".join(current.text).strip()
        if isinstance(value, str) and len(value) > 10000:
            return
        if current.prop and value not in ("", None):
            ancestor = next((f for f in reversed(self.stack) if f.item is not None), None)
            if ancestor is not None:
                previous = ancestor.item.get(current.prop)
                if previous is None:
                    ancestor.item[current.prop] = value
                elif isinstance(previous, list):
                    previous.append(value)
                else:
                    ancestor.item[current.prop] = [previous, value]
        if current.item is not None and current.item.get("@type") == "Product":
            self.products.append(current.item)

    def collect(self, html):
        self.feed(html)
        while self.stack:
            self._finish()
        return self.products


def extract_microdata(html):
    if not isinstance(html, str) or len(html) > 8_000_000:
        return []
    return Microdata().collect(html)
