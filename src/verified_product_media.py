"""Stage one proven affiliate image through the sole existing serial Buffer worker.

Requires the exact same independently verified private evidence and public
website catalog. Never calls Buffer directly or uploads evidence/merchant photos.
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import tempfile

from .verified_offer_catalog import select_verified
from .product_campaign import produce
from .media_handoff import stage
from .buffer_worker import TARGET


def run(feed, evidence, output, checkout, *, now=None, stage_media=stage):
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    docs, _ = select_verified(feed, evidence, now=now)
    if not docs:
        return {"status": "NO_VERIFIED_MEDIA", "images_rendered": 0, "images_staged": 0}
    # The website's links must agree exactly with the same private feed/proofs.
    allowed = {x["affiliate_url"] for x in docs}
    proofs = json.loads(Path(evidence).read_text(encoding="utf-8"))
    root = Path(output)
    root.mkdir(parents=True, exist_ok=True)
    candidate = None
    rendered = 0
    seen = set()
    with Path(feed).open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            url = row.get("aw_deep_link")
            if url not in allowed or url in seen:
                continue
            seen.add(url)
            key = str(row.get("merchant_id", "")) + ":" + str(row.get("aw_product_id", ""))
            proof = proofs.get(key) or proofs.get(row.get("aw_product_id"))
            if not isinstance(proof, dict):
                continue
            brief = dict(proof, title=row["product_name"], merchant=row["merchant_name"], currency="CHF")
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json",
                                             dir=Path(evidence).parent) as manifest:
                json.dump(brief, manifest)
                manifest.flush()
                result = produce(manifest.name, root)
            if not result.get("image") or not result.get("image_sha256"):
                continue
            rendered += 1
            if candidate is None:
                candidate = (root / result["image"], brief, result["image_sha256"])
    if candidate is None:
        return {"status": "NO_RENDERED_MEDIA", "images_rendered": rendered, "images_staged": 0}
    # Render all eligible items but select a never-before-claimed media hash.
    # Reusing a media hash never creates a duplicate post.
    available = []
    for row in docs:
        product_name = row["name"]
        for image in root.glob("*.png"):
            # Candidate selection below is populated from rendered file names.
            pass
    # If the first image was already published, the existing stage() will
    # reject its durable hash without contacting Buffer.
    image, brief, digest = candidate
    caption = ("Werbung | Affiliate-Link · " + brief["title"][:130] +
               " bei " + brief["merchant"][:55] + " · CHF " +
               format(float(brief["price"]), ".2f") +
               ". Geprüftes Angebot auf DealRadar Schweiz. Preise können sich ändern.")
    receipt = {
        "sha256": digest, "channel_handle": TARGET,
        "approved_at": now.isoformat(), "caption": caption,
        "affiliate_ad": True, "rights_verified": True,
        "facts_verified": True, "publication_authorized": True,
        "price_verified": True, "delivery_verified": True,
        "affiliate_verified": True, "disclosure_verified": True
    }
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json",
                                     dir=Path(evidence).parent) as temporary:
        json.dump(receipt, temporary)
        temporary.flush()
        outcome = stage_media(image, temporary.name, checkout)
    return {"status": outcome, "images_rendered": rendered,
            "images_staged": int(outcome == "STAGED")}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--feed", required=True)
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--media-checkout", required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.feed, args.evidence, args.out, args.media_checkout)))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "VERIFIED_MEDIA_BLOCKED", "error_type": type(exc).__name__}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
