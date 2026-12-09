"""Private merchant lookup. Explicit host authorization and evidence required."""
import os, json, time, hashlib, socket, ipaddress
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener
from urllib.robotparser import RobotFileParser
from .awin_promotions import collect, NoRedirect
from .merchant_product_data import extract
from .product_campaign import produce

def read(url, hosts):
    p = urlsplit(url)
    if p.scheme != "https" or p.hostname not in hosts or p.username or p.password or p.port not in (None,443):
        raise ValueError("HOST_NOT_AUTHORIZED")
    addresses = socket.getaddrinfo(p.hostname, 443, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError("NON_PUBLIC_HOST")
    opener = build_opener(NoRedirect())
    with opener.open(Request(url, headers={"User-Agent":"DealRadarProductResearch/1.0"}), timeout=8) as response:
        data = response.read(2000001)
    if len(data)>2000000:
        raise ValueError("BODY_TOO_LARGE")
    return data.decode("utf-8", errors="replace")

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
    seen = set()
    for offer in sorted(offers, key=lambda o: state.get(hashlib.sha256(o.get("url","").encode()).hexdigest(),0)):
        url = offer.get("url","")
        host = urlsplit(url).hostname
        key = hashlib.sha256(url.encode()).hexdigest()
        if host not in hosts or url in seen or counts["pages"]>=20 or now-state.get(key,0)<21600:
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
            products = extract(read(url,hosts),url)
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
        except Exception:
            counts["blocked"]+=1
    state_path.write_text(json.dumps(state,sort_keys=True))
    print(json.dumps(dict(counts, tracked=len(state), restored=restored)))

if __name__=="__main__":
    main()
