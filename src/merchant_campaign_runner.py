"""Private merchant lookup. Explicit host authorization and evidence required."""
import os, json, time, hashlib, socket, ipaddress
from pathlib import Path
from urllib.parse import urlsplit, urljoin
from collections import Counter
from html.parser import HTMLParser
from urllib.request import Request, build_opener
from urllib.error import HTTPError
from urllib.robotparser import RobotFileParser
from .awin_promotions import collect, NoRedirect, valid_url
from .awin_offer_enrichment import enrich
from .awin_priority import rank_offers
import csv
from .merchant_product_data import extract
from .product_campaign import produce
from .swiss_discovery import add_private, candidate, rotate_links, seed_links

def read(url, hosts, allowed_path=None):
    """Follow bounded same-host HTTPS redirects; recheck every destination."""
    origin = urlsplit(url).hostname
    opener = build_opener(NoRedirect())
    visited = set()
    for hop in range(6):
        p = urlsplit(url)
        if (p.scheme != "https" or p.hostname not in hosts or p.hostname != origin
                or p.username or p.password or p.port not in (None,443)):
            raise ValueError("HOST_NOT_AUTHORIZED")
        if url in visited:
            raise ValueError("REDIRECT_LOOP")
        visited.add(url)
        if allowed_path is not None and not allowed_path(url):
            raise ValueError("ROBOTS_DISALLOWED")
        addresses = socket.getaddrinfo(p.hostname, 443, type=socket.SOCK_STREAM)
        if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
            raise ValueError("NON_PUBLIC_HOST")
        try:
            with opener.open(Request(url, headers={"User-Agent":"DealRadarProductResearch/1.0","Accept":"text/html,application/xhtml+xml,text/plain"}), timeout=8) as response:
                data = response.read(8000001)
        except HTTPError as exc:
            try:
                if exc.code in (301,302,303,307,308):
                    location = exc.headers.get("Location")
                    if not location or hop == 5:
                        raise ValueError("REDIRECT_LIMIT_OR_MISSING_LOCATION")
                    url = urljoin(url, location).split("#")[0]
                    continue
                if p.path == "/robots.txt" and hop == 0 and exc.code in (404,410):
                    return "User-agent: *\nDisallow:"
                raise
            finally:
                exc.close()
        if len(data)>8000000:
            raise ValueError("BODY_TOO_LARGE")
        return data.decode("utf-8", errors="replace")
    raise ValueError("REDIRECT_LIMIT")

class ProductLinks(HTMLParser):
    def __init__(self, base):
        super().__init__()
        self.base = base
        self.links = set()
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag != "a" or not a.get("href"):
            return
        url = urljoin(self.base, a["href"]).split("#")[0]
        p = urlsplit(url)
        if p.scheme == "https" and p.hostname == urlsplit(self.base).hostname and not p.username and not p.password and not p.query:
            if any(s in p.path.lower() for s in ("/product/", "/products/", "/produkt/", "/produkte/", "/p/", "/artikel/", "/produit/", "/prodotti/", "/shop/product/")):
                self.links.add(url)
            elif p.path.lower().endswith((".html", ".htm")) and p.path.count("/") >= 2:
                self.links.add(url)

def main(offers_snapshot=None):
    hosts = set(os.getenv("AWIN_AUTHORIZED_MERCHANT_HOSTS","").lower().split(","))
    hosts.discard("")
    if offers_snapshot is None:
        summary, offers = collect(os.getenv("AWIN_PUBLISHER_ID","3142204").strip(),os.getenv("AWIN_API_TOKEN","").strip())
    else:
        summary, offers = offers_snapshot
    # Joined Awin offers are discovery candidates, not permission to reuse assets.
    discovered = {urlsplit(o["url"]).hostname for o in offers if o.get("url")}
    discovered.discard(None)
    hosts.update(discovered)
    root = Path(os.getenv("RUNNER_TEMP","/tmp"))
    evidence = root / "merchant-evidence"
    feed = root / "awin-products.csv"
    product_links = {}
    if feed.is_file():
        with feed.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                if row.get("currency") == "CHF" and valid_url(row.get("aw_deep_link"), affiliate=True) and valid_url(row.get("merchant_deep_link")):
                    product_links.setdefault((str(row.get("merchant_id")), row["merchant_deep_link"]), set()).add(row["aw_deep_link"])
    counts = {"offers":len(offers),"candidate_hosts":len(hosts), "robots_allowed":0,"pages":0,"products":0,"campaigns":0,"blocked":0}
    state_path = root / "merchant-progress.json"
    try:
        state = json.loads(state_path.read_text())
    except FileNotFoundError:
        state = {}
    now = time.time()
    state = {k:v for k,v in state.items() if isinstance(v,(int,float)) and now-v < 86400}
    restored = len(state)
    robots = {}
    errors = Counter()
    seeds = root / "discovery-seeds.json"
    pool = json.loads(seeds.read_text()) if seeds.is_file() else {}
    candidates = []
    discovered_products = 0
    verified_link_matches = 0
    seen = set()
    for offer in rank_offers(offers, state, root / "awin-merchant-priority.json"):
        url = offer.get("url","")
        host = urlsplit(url).hostname
        key = hashlib.sha256(url.encode()).hexdigest()
        if host not in hosts or url in seen or counts["pages"]>=40 or now-state.get(key,0)<21600:
            continue
        seen.add(url)
        try:
            if host not in robots:
                rp = RobotFileParser()
                rp.parse(read("https://"+host+"/robots.txt",hosts).splitlines())
                robots[host] = rp
            if not robots[host].can_fetch("DealRadarProductResearch",url):
                continue
            counts["robots_allowed"]+=1
            counts["pages"]+=1
            state[key] = now
            html = read(url,hosts, lambda target: robots[host].can_fetch("DealRadarProductResearch",target))
            products = extract(html,url)
            if row := candidate(offer, url, products):
                candidates.append(row)
            if not products:
                links = ProductLinks(url)
                links.feed(html)
                extra = seed_links(pool, offer)
                children = rotate_links(extra, state, now)[:2]
                children.extend(rotate_links(links.links - set(children), state, now))
                for child in children[:5]:
                    if counts["pages"] >= 40:
                        break
                    child_key = hashlib.sha256(child.encode()).hexdigest()
                    if child in seen or now-state.get(child_key,0)<21600 or not robots[host].can_fetch("DealRadarProductResearch",child):
                        continue
                    seen.add(child)
                    counts["pages"] += 1
                    state[child_key] = now
                    try:
                        time.sleep(1)
                        found = extract(read(child,hosts, lambda target: robots[host].can_fetch("DealRadarProductResearch",target)),child)
                        if row := candidate(offer, child, found):
                            candidates.append(row)
                        discovered_products += len(found)
                        counts["products"] += len(found)
                        advertiser = offer.get("advertiser") or {}
                        merchant_id = str(advertiser.get("id") or advertiser.get("advertiserId") or "")
                        links_for_product = product_links.get((merchant_id, child), set())
                        if found and len(links_for_product) == 1:
                            verified_link_matches += len(found)
                    except Exception as exc:
                        errors[type(exc).__name__ + (":" + str(exc.code) if hasattr(exc,"code") else "")] += 1
                        counts["blocked"] += 1
            counts["products"]+=len(products)
            for product in products:
                # Existing trusted evidence workflow must supply a manifest and
                # local original photo. Never infer rights from public HTML.
                manifest = evidence / (hashlib.sha256(url.encode()).hexdigest()+".json")
                if not manifest.is_file():
                    continue
                proof = json.loads(manifest.read_text())
                if (proof.get("product_url") != url or str(proof.get("price")) != product["price"]
                    or proof.get("affiliate_url") != offer.get("urlTracking")
                    or not product["swiss_delivery_hint"]):
                    continue
                produce(manifest, root/"merchant-campaigns")
                counts["campaigns"]+=1
            time.sleep(1)
        except Exception as exc:
            errors[type(exc).__name__ + (":" + str(exc.code) if isinstance(exc,HTTPError) else ":" + str(exc) if isinstance(exc,ValueError) and str(exc) in ("HOST_NOT_AUTHORIZED","NON_PUBLIC_HOST","BODY_TOO_LARGE") else "")] += 1
            counts["blocked"]+=1
    state_path.write_text(json.dumps(state,sort_keys=True))
    counts["direct_candidates"] = len(candidates)
    try:
        counts["private_rows_added"] = add_private(feed, candidates, os.getenv("AWIN_API_TOKEN", ""))
    except Exception as exc:
        errors["PRIVATE_IMPORT_" + type(exc).__name__] += 1
    print(json.dumps(dict(counts, tracked=len(state), restored=restored, discovered_products=discovered_products, product_feed_link_matches=verified_link_matches, errors=dict(errors))))

if __name__=="__main__":
    main()
