"""Private runtime bridge: Awin CSV feed + independently verified evidence."""
import csv
import gzip
import json
from pathlib import Path
from decimal import Decimal
from datetime import datetime, timezone, timedelta
from .product_campaign import produce, validate

def run(feed, evidence, output, limit=50):
    feed, evidence = Path(feed), Path(evidence).resolve()
    records = json.loads(evidence.read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc)
    results = []
    opener = gzip.open if feed.suffix == ".gz" else open
    with opener(feed, "rt", encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            if len(results) >= limit:
                break
            key = row.get("aw_product_id")
            proof = records.get(key)
            if not proof or row.get("currency") != "CHF":
                continue
            try:
                if row.get("in_stock", "").lower() not in ("1", "true", "yes"):
                    continue
                if str(row.get("merchant_id")) != str(proof["merchant_id"]):
                    continue
                if row.get("aw_deep_link") != proof["affiliate_url"]:
                    continue
                if row.get("merchant_deep_link") != proof["product_url"]:
                    continue
                if row.get("merchant_image_url") != proof["image_url"]:
                    continue
                if Decimal(row["search_price"]) != Decimal(str(proof["price"])):
                    continue
                updated = datetime.fromisoformat(row["last_updated"].replace("Z", "+00:00"))
                if updated.tzinfo is None or not timedelta(0) <= now-updated <= timedelta(hours=6):
                    continue
                brief = dict(proof, title=row["product_name"], merchant=row["merchant_name"], currency="CHF")
                validate(brief, evidence.parent, now)
                import tempfile
                with tempfile.NamedTemporaryFile(mode="w", suffix=".json", dir=evidence.parent, encoding="utf-8") as manifest:
                    json.dump(brief, manifest)
                    manifest.flush()
                    results.append(produce(manifest.name, output))
            except (ValueError, KeyError, ArithmeticError, TypeError):
                continue
    return results

if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("feed")
    p.add_argument("evidence")
    p.add_argument("output")
    args = p.parse_args()
    print(json.dumps({"campaigns": run(args.feed, args.evidence, args.output)}))
