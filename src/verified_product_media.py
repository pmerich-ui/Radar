"""Produce original evidence-based affiliate images and short videos, then stage one.

Uses only private current Awin+merchant proof and the pre-existing serialized
Buffer media branch. Never contacts Buffer directly, and never republishes the
same product/price/content-kind regardless of media encoding differences.
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import re
from pathlib import Path
import tempfile
import subprocess

from .verified_offer_catalog import select_verified
from .product_campaign import produce
from .media_handoff import stage, expired_reservation
from .buffer_worker import TARGET, PRIMARY_TARGET, TARGET_CHANNELS, delivery_claims


def rank_proven_rows(rows, priority_path=None):
    """Rank only by Awin-approved CHF sales counts from the encrypted ledger."""
    rows = list(rows)
    if not priority_path or not Path(priority_path).is_file():
        return rows
    try:
        data = json.loads(Path(priority_path).read_text(encoding="utf-8"))
        if not isinstance(data, list) or len(data) > 5000:
            raise ValueError("INVALID_PRIORITY")
        ranking = {}
        commission_order = {}
        offer_ranking = {}
        for index, record in enumerate(data):
            if not isinstance(record, dict):
                raise ValueError("INVALID_PRIORITY")
            merchant = str(record.get("advertiser_id", ""))
            sales = record.get("approved_sales")
            if not merchant.isdigit() or type(sales) is not int or not 0 <= sales <= 10_000_000:
                raise ValueError("INVALID_PRIORITY")
            ranking[merchant] = sales
            if sales > 0:
                commission_order[merchant] = index
            for offer, count in record.get("offer_priority", {}).items():
                if not re.fullmatch(r"[0-9a-f]{24}", offer) or type(count) is not int or not 0 <= count <= 10_000_000:
                    raise ValueError("INVALID_OFFER_PRIORITY")
                offer_ranking[offer] = count
        def score(row):
            offer = hashlib.sha256((str(row.get("merchant_id", "")) + ":" + str(row.get("aw_product_id", ""))).encode()).hexdigest()[:24]
            return (-offer_ranking.get(offer, 0), -ranking.get(str(row.get("merchant_id", "")), 0), commission_order.get(str(row.get("merchant_id", "")), 5000))
        return sorted(rows, key=score)
    except (OSError, ValueError, TypeError, AttributeError):
        # A broken private ranking must never block already proven product facts.
        return rows


def sales_price_rank(row):
    try:
        price = float(row.get("search_price", ""))
    except (ValueError, TypeError):
        return 4
    return 0 if 0 < price <= 25 else 1 if 25 < price <= 50 else 2 if 50 < price <= 150 else 3


def seasonal_rank(row, now):
    """Prefer explicit seasonal product names in December, within price bands."""
    if now.month != 12 or now.day > 24:
        return 0
    title = str(row.get("product_name", "")).casefold()
    return 0 if re.search(r"weihnacht|advent|christmas|noël|natale|geschenkset", title) else 1


def _key(brief, kind):
    basis = "|".join((kind, str(brief["merchant_id"]), str(brief["aw_product_id"]), format(float(brief["price"]), ".2f")))
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()


def _receipt(brief, digest, content_key, now, target=TARGET):
    if target not in TARGET_CHANNELS:
        raise ValueError("INVALID_TARGET")
    offer_id = hashlib.sha256((str(brief["merchant_id"]) + ":" + str(brief["aw_product_id"])).encode()).hexdigest()[:24]
    caption = ("Werbung | Affiliate-Link · " + brief["title"][:130] +
               " bei " + brief["merchant"][:55] + " · CHF " +
               format(float(brief["price"]), ".2f") +
               ". Geprüftes Angebot auf DealRadar Schweiz. Preise können sich ändern. "
               "Angebot: https://pmerich-ui.github.io/Radar/?src=" + target + "&offer=" + offer_id + "#angebote")
    if brief.get("video_concept") in ("purchase_check", "product_showcase", "product_showcase_main"):
        caption = ("Werbung | Affiliate-Link · Kaufcheck: " + brief["title"][:130] +
                   " · CHF " + format(float(brief["price"]), ".2f") +
                   " bei " + brief["merchant"][:55] +
                   ". Lieferkosten und Rückgabebedingungen beim Händler prüfen. Preise können sich ändern. "
                   "Produkt: https://pmerich-ui.github.io/Radar/?src=" + target + "&offer=" + offer_id + "#angebote")
    if brief.get("image_purchase_url"):
        caption = ("Werbung | Affiliate-Link · " + brief["image_purchase_url"] +
                   (" · Kaufcheck: " if brief.get("conversion_variant") else " · ") + brief["title"][:100] + " · CHF " + format(float(brief["price"]), ".2f") +
                   ". Preis kann sich ändern. Produktcode " + offer_id[:8].upper())
    rights = {}
    if brief.get("image_source") == "authenticated_awin_datafeed":
        rights = {"product_photo_sha256": brief["photo_sha256"], "image_rights_source": brief["image_source"], "image_rights_policy": brief["rights_policy_url"]}
    return {
        **rights,
        "offer_id": offer_id, "sha256": digest, "channel_handle": target, "content_key": content_key,
        "approved_at": now.isoformat(), "caption": caption,
        "affiliate_ad": True, "rights_verified": True, "facts_verified": True,
        "publication_authorized": True, "price_verified": True,
        "delivery_verified": True, "affiliate_verified": True,
        "disclosure_verified": True
    }


def _run_kind(feed, evidence, output, checkout, *, now=None, stage_media=stage, priority_path=None, kind, scripted=False, target=TARGET, preferred_offer=None, batch_seen=None, render_limit=None, require_photo=False, rendered=None):
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    docs, _ = select_verified(feed, evidence, now=now)
    empty = {"images_rendered": 0, "videos_rendered": 0, "images_staged": 0, "videos_staged": 0}
    if not docs:
        return {"status": "NO_VERIFIED_MEDIA", **empty}
    # One out of three hourly slots targets a short affiliate video, subject
    # to available independent proof and the provider's posting/cooldown gate.
    allowed = {x["affiliate_url"] for x in docs}
    proofs = json.loads(Path(evidence).read_text(encoding="utf-8"))
    root = Path(output)
    root.mkdir(parents=True, exist_ok=True)
    candidates, seen = [], set()
    render_failures = attempts = 0
    from .sales_first import previously_staged, legacy_staged, category_rank
    from .conversion_optimizer import feedback, retry_variant
    hints = feedback(checkout, now)
    used_offers = previously_staged(checkout)
    with Path(feed).open(encoding="utf-8-sig", newline="") as stream:
        def order(row):
            offer_id = hashlib.sha256((str(row.get("merchant_id", "")) + ":" + str(row.get("aw_product_id", ""))).encode()).hexdigest()[:24]
            return (0 if offer_id == preferred_offer else 1, int(offer_id in used_offers or legacy_staged(checkout, row)), sales_price_rank(row), category_rank(row), seasonal_rank(row, now))
        ordered_rows = rank_proven_rows(sorted(csv.DictReader(stream), key=order), priority_path)
        for row in sorted(ordered_rows, key=lambda row: order(row)[:2]):
            url = row.get("aw_deep_link")
            if url not in allowed or url in seen:
                continue
            seen.add(url)
            key = str(row.get("merchant_id", "")) + ":" + str(row.get("aw_product_id", ""))
            proof = proofs.get(key) or proofs.get(row.get("aw_product_id"))
            if not isinstance(proof, dict):
                continue
            brief = dict(proof, title=row["product_name"], merchant=row["merchant_name"], currency="CHF")
            if (require_photo or kind == "video" or target == PRIMARY_TARGET) and (brief.get("visual_mode") == "original_typography"
                                    or not brief.get("photo") or not brief.get("photo_sha256")):
                # The offer remains valid for the catalog/images. Move on to the
                # next product rather than advertising a product nobody can see.
                continue
            key_kind = "video_product_showcase" if kind == "video" and scripted else kind
            # Versioned semantic identity for the newly required, exact-photo
            # QR creative. An older text-only or pre-QR still cannot prove this
            # purchase format, but every QR photo campaign remains once-only per
            # product/price/channel. Never delete or reset historical locks.
            if kind == "image" and brief.get("photo") and brief.get("photo_sha256"):
                key_kind = "image_product_qr_v1"
            if key_kind == "video_product_showcase":
                brief["video_concept"] = "product_showcase"
            # Historical secondary-account keys and all existing locks stay intact.
            if target == PRIMARY_TARGET:
                key_kind += "_erco227"
                brief["campaign_channel"] = target
                if kind == "video":
                    brief["video_concept"] = "product_showcase_main"
            if kind == "image" or (kind == "video" and scripted):
                from .campaign_purchase import purchase_path
                try:
                    purchase = purchase_path(brief, target)
                except ValueError:
                    # A real commercial image must have a valid commission path.
                    continue
                brief["image_purchase_url"] = purchase["url"]
                brief["image_purchase_code"] = purchase["code"]
                if kind == "video":
                    low = hints.get(target, {}).get("hook") == "LOW_RETENTION"
                    brief["conversion_variant"] = ("price_first" if target == PRIMARY_TARGET else "product_first") if not low else ("product_first" if target == PRIMARY_TARGET else "price_first")
                    if retry_variant(checkout, _key(brief, key_kind), target, purchase["offer_id"], hints):
                        key_kind += "_retention_v2"
                        brief["conversion_variant"] = "detail_first"
            content_key = _key(brief, key_kind)
            # Preserve locks written before prices were normalised.
            price = format(float(brief["price"]), ".2f")
            aliases = {price, price.rstrip("0").rstrip("."), str(float(price)), str(brief["price"])}
            keys = {hashlib.sha256("|".join((key_kind, str(brief["merchant_id"]), str(brief["aw_product_id"]), value)).encode()).hexdigest()
                    for value in aliases}
            if any((Path(checkout) / "content-locks" / (k + ".json")).exists()
                   and (k != content_key or not expired_reservation(checkout, k)) for k in keys):
                continue
            if batch_seen is not None and content_key in batch_seen:
                continue
            if attempts >= (render_limit if render_limit is not None else (3 if kind == "video" else 50)):
                break
            attempts += 1
            try:
                if kind == "video":
                    # Original, programmatically synthesized audio; no third-party music.
                    from .producer import music
                    seed = int(content_key[:8], 16)
                    audio_name = "original-" + content_key[:16] + ".wav"
                    audio_path = Path(evidence).parent / audio_name
                    music(audio_path, 18 if scripted else 15, seed)
                    brief["audio"] = audio_name
                    brief["audio_sha256"] = hashlib.sha256(audio_path.read_bytes()).hexdigest()
                    brief["audio_rights_evidence"] = "dealradar_original_programmatic_synthesis"
                    if scripted and not brief.get("voice_rights_evidence"):
                        from .creative_optimizer import narration
                        brief.update(narration(brief, Path(evidence).parent, content_key) or {})
                with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json",
                                                 dir=Path(evidence).parent) as manifest:
                    json.dump(brief, manifest)
                    manifest.flush()
                    result = produce(manifest.name, root)
            except (OSError, ValueError, subprocess.SubprocessError):
                # An individual failed render must not suppress the other
                # products or the alternate media format. No handoff occurred.
                render_failures += 1
                continue
            media_name = result.get("video" if kind == "video" else "image")
            digest = result.get("video_sha256" if kind == "video" else "image_sha256")
            if not media_name or not digest:
                continue
            if kind == "video" and (result.get("technical_qa", {}).get("status") != "TECHNICAL_PASS"
                                    or result.get("product_photo_scenes") != 4
                                    or result.get("product_photo_sha256") != brief.get("photo_sha256")):
                continue
            if batch_seen is not None or rendered is not None:
                from .buffer_delivery import image_qa
                path = root / media_name
                if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                    render_failures += 1
                    continue
                if kind == "image" and not image_qa(path):
                    render_failures += 1
                    continue
                if rendered is not None:
                    rendered(kind, content_key, digest)
            candidates.append((root / media_name, brief, digest, content_key))
            # A video render is expensive. At most three new candidate videos
            # per hourly invocation; only one may enter the publishing slot.
            if kind == "video" and len(candidates) >= 3:
                break
    counts = {**empty, "images_rendered": len(candidates) if kind == "image" else 0,
              "videos_rendered": len(candidates) if kind == "video" else 0,
              "render_failures": render_failures}
    if stage_media is None:
        return {"status": "BATCH_RENDERED", **counts}
    if not candidates:
        return {"status": "NO_NEW_VERIFIED_" + kind.upper(), **counts}
    for media, brief, digest, content_key in candidates:
        if delivery_claims(checkout, digest):
            continue
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json",
                                         dir=Path(evidence).parent) as temporary:
            receipt = _receipt(brief, digest, content_key, now, target)
            offer = next((o for o in docs if o["id"] == receipt["offer_id"] and o["affiliate_url"] == brief["affiliate_url"]), None)
            if offer is None:
                continue
            receipt.update(price_chf=offer["price"], expires_at=offer["expires_at"],
                           link_sha256=hashlib.sha256(offer["affiliate_url"].encode()).hexdigest())
            json.dump(receipt, temporary)
            temporary.flush()
            try:
                outcome = stage_media(media, temporary.name, checkout)
            except ValueError as exc:
                if str(exc) == "READY_SLOT_OCCUPIED":
                    return {"status": "WAITING_FOR_DELIVERY", **counts}
                raise
        if outcome in ("STAGED", "ALREADY_STAGED"):
            counts["videos_staged" if kind == "video" else "images_staged"] = int(outcome == "STAGED")
            return {"status": outcome, **counts}
        if outcome != "DUPLICATE_PREVENTED":
            raise ValueError("UNEXPECTED_HANDOFF_RESULT")
    return {"status": "ALL_MEDIA_ALREADY_CLAIMED", **counts}


def run(feed, evidence, output, checkout, *, now=None, stage_media=stage, priority_path=None, scripted=False, target=TARGET, preferred_offer=None, prefer_image=False, require_photo=False, render_limit=None, rendered=None):
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    preferred = "image" if prefer_image else ("video" if scripted or now.hour % 3 == 0 else "image")
    options = dict(now=now, stage_media=stage_media, priority_path=priority_path, scripted=scripted, target=target, preferred_offer=preferred_offer, require_photo=require_photo, render_limit=render_limit, rendered=rendered)
    result = _run_kind(feed, evidence, output, checkout, kind=preferred, **options)
    # Try the alternate format only when no candidate was rendered.
    # Never bypass a delivery lock, occupied slot or ambiguous publisher result.
    if result["status"] == "NO_NEW_VERIFIED_" + preferred.upper():
        alternate = "image" if preferred == "video" else "video"
        alternate_result = _run_kind(feed, evidence, output, checkout, kind=alternate, **options)
        alternate_result["render_failures"] = (result.get("render_failures", 0)
                                               + alternate_result.get("render_failures", 0))
        return alternate_result
    return result


def run_dual(feed, evidence, output, checkout, **options):
    """One serialized slot. Primary gets first chance; a completed primary
    offer gives the secondary a chance at its own original creative next run."""
    from .buffer_worker import delivery_marker
    first, preferred = PRIMARY_TARGET, None
    try:
        previous = json.loads((Path(checkout) / "ready/receipt.json").read_text())
        old_target = previous["channel_handle"]
        marker = delivery_marker(checkout, previous["sha256"], old_target)
        if previous.get("affiliate_ad") is True and old_target == PRIMARY_TARGET and json.loads(marker.read_text()).get("status") == "SCHEDULED":
            first = TARGET
            preferred = previous.get("offer_id")
    except (OSError, ValueError, KeyError, TypeError):
        pass
    for target in (first, TARGET if first == PRIMARY_TARGET else PRIMARY_TARGET):
        result = run(feed, evidence, output, checkout, target=target,
                     preferred_offer=preferred if target == TARGET else None, **options)
        if result["status"] not in ("NO_NEW_VERIFIED_VIDEO", "NO_NEW_VERIFIED_IMAGE", "ALL_MEDIA_ALREADY_CLAIMED", "NO_VERIFIED_MEDIA"):
            return {**result, "channel_handle": target}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--feed", required=True)
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--media-checkout", required=True)
    parser.add_argument("--priority")
    parser.add_argument("--scripted-video", action="store_true")
    parser.add_argument("--daily-state", help="Runner-local copy of non-sensitive production counts")
    args = parser.parse_args()
    try:
        if args.daily_state:
            from .daily_campaign import run_daily
            result = run_daily(args.feed, args.evidence, args.out, args.media_checkout,
                               state_path=args.daily_state, priority_path=args.priority)
        else:
            result = run_dual(args.feed, args.evidence, args.out, args.media_checkout,
                              priority_path=args.priority, scripted=args.scripted_video)
        print(json.dumps(result))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "VERIFIED_MEDIA_BLOCKED", "error_type": type(exc).__name__}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
