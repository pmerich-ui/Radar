import csv, gzip, io, os, time, tempfile, sqlite3, hashlib
from datetime import datetime, timezone
from pathlib import Path
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
from urllib.request import build_opener, Request
from urllib.error import HTTPError, URLError
from .awin_promotions import NoRedirect

def run(url, *, append=False):
    p = urlsplit(url.strip())
    if p.scheme != "https" or p.hostname not in {"productdata.awin.com","productdata.awin1.com"} or p.username or p.password or p.port not in (None,443):
        raise ValueError("UNSUPPORTED_FEED_URL")
    root = Path(os.environ["RUNNER_TEMP"])
    target = root / "awin-products.csv"
    for attempt in range(1,4):
        try:
            with tempfile.TemporaryFile() as raw:
                with build_opener(NoRedirect()).open(Request(url.strip()), timeout=180) as response:
                    total = 0
                    while chunk := response.read(1024*1024):
                        total += len(chunk)
                        if total > 512*1024*1024: raise ValueError("COMPRESSED_LIMIT")
                        raw.write(chunk)
                raw.seek(0)
                magic = raw.read(2)
                raw.seek(0)
                stream = gzip.GzipFile(fileobj=raw) if magic == b"\x1f\x8b" else raw
                reader = csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8-sig", newline=""))
                if not {"currency","search_price","aw_product_id"}.issubset(reader.fieldnames or []):
                    raise ValueError("INVALID_FEED_SCHEMA")
                from .swiss_discovery import collect_seed
                import json
                pool = {}
                from .sales_first import sample, save_samples
                photo_pool = {}
                hour = datetime.now(timezone.utc).strftime("%Y%m%d%H")
                count = scanned = 0
                header = [*(f for f in reader.fieldnames if f not in {"feed_retrieved_at", "dealradar_image_source"}), "feed_retrieved_at", "dealradar_image_source"]
                seen = set()
                # Other active Awin merchant feeds may have extra/missing optional
                # columns. Project into the existing trusted header, but require
                # every field needed for independent publisher/price checking.
                if append and target.exists():
                    with target.open(encoding="utf-8", newline="") as existing_stream:
                        old_reader = csv.DictReader(existing_stream)
                        required = {"merchant_id", "aw_product_id", "currency", "search_price",
                                    "in_stock", "merchant_deep_link", "aw_deep_link", "product_name"}
                        if not required.issubset(set(reader.fieldnames or [])):
                            raise ValueError("AWIN_EXTRA_FEED_MISSING_REQUIRED_FIELDS")
                        if not required.issubset(set(old_reader.fieldnames or [])):
                            raise ValueError("AWIN_EXISTING_FEED_MISSING_REQUIRED_FIELDS")
                        header = list(old_reader.fieldnames)
                        if "dealradar_image_source" not in header:
                            header.append("dealradar_image_source")
                        seen = {(r.get("merchant_id", "") + ":" + r.get("aw_product_id", ""))
                                for r in old_reader if r.get("merchant_id") and r.get("aw_product_id")}
                with target.with_suffix(".tmp").open("w",encoding="utf-8",newline="") as out:
                    writer = csv.DictWriter(out,fieldnames=header,extrasaction="ignore")
                    writer.writeheader()
                    if append and target.exists():
                        with target.open(encoding="utf-8", newline="") as old_stream:
                            for old in csv.DictReader(old_stream):
                                writer.writerow(old)
                    for row in reader:
                        scanned += 1
                        if scanned > 3000000: raise ValueError("ROW_LIMIT")
                        if row.get("currency") != "CHF":
                            sample(photo_pool, row, hour)
                            if not append:
                                collect_seed(pool, row, hour)
                            continue
                        try:
                            price = Decimal(row.get("search_price",""))
                            if not price.is_finite() or price <= 0: continue
                        except (InvalidOperation,TypeError): continue
                        key = row.get("merchant_id", "") + ":" + row.get("aw_product_id", "")
                        if append and key in seen:
                            continue
                        if append and key != ":":
                            seen.add(key)
                        if append and not row.get("merchant_id"):
                            continue
                        row["feed_retrieved_at"] = datetime.now(timezone.utc).isoformat()
                        # Only this authenticated Awin import may set this provenance.
                        row["dealradar_image_source"] = "authenticated_awin_datafeed" if row.get("merchant_image_url") else ""
                        writer.writerow(row)
                        count += 1
                target.with_suffix(".tmp").replace(target)
                save_samples(root, photo_pool, hour, append=append)
                if pool:
                    with tempfile.NamedTemporaryFile("w", dir=root, delete=False) as sample:
                        json.dump({mid: [url for _, url in entries] for mid, entries in pool.items()}, sample)
                    Path(sample.name).replace(root / "discovery-seeds.json")
                print("AWIN_FEED_ROWS_SCANNED="+str(scanned))
                print("AWIN_FEED_CHF_PRICE_ROWS="+str(count))
                print("AWIN_FEED_APPEND_MODE="+str(append))
                return
        except (OSError, HTTPError, URLError) as exc:
            print("AWIN_FEED_ATTEMPT_FAILED:"+str(attempt)+":"+type(exc).__name__+(":"+str(exc.code) if hasattr(exc,"code") else ""))
            if isinstance(exc,HTTPError) and exc.code not in (408,429,500,502,503,504): break
            if attempt < 3: time.sleep(15*attempt)
    raise RuntimeError("FEED_DOWNLOAD_FAILED")

