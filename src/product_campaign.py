"""Render evidence-gated Swiss affiliate campaign drafts from real product photos.

Inputs must be supplied by the authorized research/rights workflow. This module
does not verify external claims or approve publication; it refuses absent evidence.
Never commit merchant assets, private manifests or links to a public repository.
"""
from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter
from .video_qa_agent import inspect


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _local_asset(root, name, expected_sha):
    p = (root / name).resolve()
    if not p.is_relative_to(root) or not p.is_file() or not re.fullmatch(r"[a-f0-9]{64}", expected_sha or ""):
        raise ValueError("ASSET_MISSING_OR_INVALID")
    if _digest(p) != expected_sha:
        raise ValueError("ASSET_HASH_MISMATCH")
    return p


def _https(value):
    p = urlsplit(value)
    return p.scheme == "https" and p.hostname and not p.username and not p.password


def validate(brief, root, now=None):
    now = now or datetime.now(timezone.utc)
    for field in ("title", "merchant", "product_url", "affiliate_url", "checked_at", "price_evidence",
                  "delivery_evidence", "rights_evidence", "affiliate_evidence"):
        if not isinstance(brief.get(field), str) or not brief[field].strip():
            raise ValueError("MISSING_" + field.upper())
    if not all(_https(brief[k]) for k in ("product_url", "affiliate_url")):
        raise ValueError("INVALID_URL")
    if urlsplit(brief["affiliate_url"]).hostname not in {"awin1.com", "www.awin1.com"}:
        raise ValueError("UNSUPPORTED_AWIN_LINK")
    checked = datetime.fromisoformat(brief["checked_at"].replace("Z", "+00:00"))
    if checked.tzinfo is None or not timedelta(0) <= now - checked <= timedelta(hours=24):
        raise ValueError("STALE_PRICE_EVIDENCE")
    if brief.get("currency") != "CHF" or brief.get("swiss_delivery") is not True:
        raise ValueError("SWISS_OFFER_REQUIRED")
    try:
        price = Decimal(str(brief["price"]))
        if not price.is_finite() or not Decimal("0.01") <= price <= Decimal("100000"):
            raise ValueError("INVALID_PRICE")
    except (InvalidOperation, KeyError):
        raise ValueError("INVALID_PRICE") from None
    if len(brief["title"]) > 150 or len(brief["merchant"]) > 60:
        raise ValueError("TEXT_TOO_LONG")
    if brief.get("visual_mode") == "original_typography":
        if brief.get("photo") or brief.get("photo_sha256") or brief["rights_evidence"] != "original_typography_no_third_party_assets":
            raise ValueError("INVALID_ORIGINAL_GRAPHICS_EVIDENCE")
        photo = None
    else:
        photo = _local_asset(root, brief.get("photo", ""), brief.get("photo_sha256"))
    audio = None
    if all(isinstance(brief.get(k), str) and brief[k].strip() for k in ("audio", "audio_sha256", "audio_rights_evidence")):
        audio = _local_asset(root, brief["audio"], brief["audio_sha256"])
    return photo, audio, price


def image_ad(brief, photo, price, target):
    canvas = Image.new("RGB", (1080, 1920), "#071d29")
    draw = ImageDraw.Draw(canvas)
    base = "/usr/share/fonts/truetype/dejavu/DejaVuSans"
    bold = lambda size: ImageFont.truetype(base + "-Bold.ttf", size)
    regular = lambda size: ImageFont.truetype(base + ".ttf", size)
    draw.text((78, 110), "DEALRADAR SCHWEIZ", font=bold(48), fill="#58e4c7")
    draw.text((78, 200), "ANGEBOT IM CHECK", font=regular(42), fill="white")
    if photo is None:
        draw.rounded_rectangle((78,340,1002,1150),radius=48,fill="#123e4b")
        draw.text((130,480),"SHOPPING",font=bold(105),fill="white")
        draw.text((130,620),"TIPP",font=bold(170),fill="#58e4c7")
        draw.text((130,900),"Preis in CHF",font=regular(55),fill="white")
    else:
        with Image.open(photo) as original:
            original = ImageOps.exif_transpose(original).convert("RGBA")
            if original.width < 400 or original.height < 400:
                raise ValueError("PRODUCT_PHOTO_TOO_SMALL")
            product = ImageOps.contain(original, (900, 820), method=Image.Resampling.LANCZOS)
            # Preserve opaque merchant photos on their original background.
            for yy in range(300,1180):
                t = (yy-300)/880
                draw.line((0,yy,1080,yy),fill=(int(9+12*t),int(38+45*t),int(48+35*t)))
            draw.ellipse((150,1010,930,1160),fill="#102c36")
            shadow = Image.new("RGBA",canvas.size)
            sd = ImageDraw.Draw(shadow)
            sd.ellipse((230,1040,850,1120),fill=(0,0,0,150))
            canvas.paste(shadow.filter(ImageFilter.GaussianBlur(25)),(0,0),shadow.filter(ImageFilter.GaussianBlur(25)))
            canvas.paste(product, ((1080-product.width)//2, 340+(820-product.height)//2),product)
    y = 1210
    line = ""
    for word in brief["title"].split():
        candidate = (line + " " + word).strip()
        if line and draw.textlength(candidate, font=bold(54)) > 920:
            draw.text((78, y), line, font=bold(54), fill="white")
            y += 72
            line = word
        else:
            line = candidate
    if line:
        draw.text((78, y), line, font=bold(54), fill="white")
    if y > 1430:
        raise ValueError("PRODUCT_TITLE_OVERFLOW")
    draw.text((78, 1490), f"CHF {price:.2f}", font=bold(100), fill="#58e4c7")
    draw.text((78, 1630), "Angebot ansehen", font=bold(52), fill="white")
    draw.text((78, 1770), "Werbung | Affiliate-Link", font=regular(36), fill="white")
    canvas.save(target)
    with Image.open(target) as rendered:
        rendered.verify()
    with Image.open(target) as rendered:
        rendered.load()
        if rendered.format != "PNG" or rendered.size != (1080, 1920) or rendered.mode != "RGB":
            raise ValueError("IMAGE_TECHNICAL_QA_FAILED")
        if all(lo == hi for lo, hi in rendered.getextrema()):
            raise ValueError("IMAGE_BLANK")


def produce(manifest, output):
    manifest = Path(manifest).resolve()
    brief = json.loads(manifest.read_text(encoding="utf-8"))
    photo, audio, price = validate(brief, manifest.parent)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(json.dumps({"renderer_version": 2, "brief": brief}, sort_keys=True).encode()).hexdigest()[:24]
    png, mp4 = output / f"{key}.png", output / f"{key}.mp4"
    report = output / f"{key}.json"
    if report.exists():
        previous = json.loads(report.read_text())
        if png.is_file() and _digest(png) == previous.get("image_sha256") and (
                not previous.get("video") or (mp4.is_file() and _digest(mp4) == previous.get("video_sha256"))):
            return previous
    image_ad(brief, photo, price, png)
    if audio is None:
        result = {"id": key, "image": png.name, "image_sha256": _digest(png), "video": None,
                  "status": "IMAGE_EVIDENCE_PENDING", "video_status": "AUDIO_EVIDENCE_MISSING", "publishable": False}
        report.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result
    # Animate only the original layout, without changing product geometry or claims.
    # Three phases: product reveal, price emphasis, stable CTA hold.
    motion = ("scale=2160:3840,zoompan=z='1+0.025*sin(PI*min(on,240)/240)':"
              "x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=1080x1920:fps=24")
    # Photo remains faithful to the underlying real asset. Audio is a supplied,
    # rights-documented track rather than a fabricated endorsement or voice.
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-loop", "1", "-framerate", "24",
                    "-i", str(png), "-stream_loop", "-1", "-i", str(audio), "-t", "15",
                    "-vf", motion, "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-movflags", "+faststart", "-threads", "2", str(mp4)],
                   check=True, timeout=180)
    qa = inspect(mp4)
    result = {"id": key, "image": png.name, "video": mp4.name, "image_sha256": _digest(png),
              "video_sha256": _digest(mp4), "technical_qa": qa,
              "status": "EXTERNAL_EVIDENCE_PENDING" if qa["status"] == "TECHNICAL_PASS" else "BLOCKED",
              "publishable": False, "requires": ["external_price_recheck", "independent_rights_review",
              "affiliate_tracking_review", "platform_publication_capability"]}
    report.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest")
    parser.add_argument("output")
    parser.add_argument("--verified-receipt", help="Private, independently verified receipt for the exact rendered video")
    parser.add_argument("--media-checkout", help="Existing clean dealradar-media checkout")
    args = parser.parse_args()
    if bool(args.verified_receipt) != bool(args.media_checkout):
        parser.error("Both handoff arguments are required together")
    result = produce(args.manifest, args.output)
    if args.verified_receipt:
        if not result.get("video") or result.get("technical_qa", {}).get("status") != "TECHNICAL_PASS":
            result["handoff"] = "NO_TECHNICALLY_VALID_VIDEO"
        else:
            from .media_handoff import stage
            result["handoff"] = stage(Path(args.output)/result["video"], args.verified_receipt, args.media_checkout)
    print(json.dumps(result))
