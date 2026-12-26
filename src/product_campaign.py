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


# Six original studio palettes, five layout variants: 30 deterministic templates.
PALETTES = [
    ((9, 14, 23), (42, 58, 78), "#b9e5ff"),
    ((20, 15, 12), (76, 52, 30), "#f4d29a"),
    ((8, 24, 23), (31, 76, 65), "#a4f2d1"),
    ((24, 12, 30), (73, 40, 88), "#e9c6ff"),
    ((22, 23, 26), (68, 72, 82), "#f0f3f8"),
    ((24, 13, 18), (82, 39, 49), "#ffc7cb"),
]


def _template(brief):
    return int(hashlib.sha256((brief["title"] + "|" + brief["merchant"] + ("|" + brief["campaign_channel"] if brief.get("campaign_channel") else "")).encode()).hexdigest()[:8], 16) % 30


def _fit(draw, text, font, width, max_size, min_size=24):
    for size in range(max_size, min_size - 1, -2):
        f = font(size)
        if draw.textlength(text, font=f) <= width:
            return f
    raise ValueError("TEXT_OVERFLOW")


def _wrap(draw, text, font, width):
    lines, line = [], ""
    for word in text.split():
        # Split unusually long tokens without dropping characters.
        while draw.textlength(word, font=font) > width:
            n = len(word)
            while n > 1 and draw.textlength(word[:n], font=font) > width:
                n -= 1
            if line:
                lines.append(line)
                line = ""
            lines.append(word[:n])
            word = word[n:]
        candidate = (line + " " + word).strip()
        if line and draw.textlength(candidate, font=font) > width:
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    return lines



def purchase_script(brief, price):
    """Original German buying-check storyboard, grounded only in verified inputs.
    No discount, functionality or delivery promise is inferred.
    """
    if brief.get("conversion_variant") in ("price_first", "product_first", "detail_first"):
        variant = brief["conversion_variant"]
        return [
            {"scene":"hook", "seconds":2, "headline":f"CHF {price:.2f}" if variant == "price_first" else "Originalprodukt" if variant == "product_first" else "Genauer Kaufcheck", "line":brief["title"], "visual":"product_and_price"},
            {"scene":"detail", "seconds":4, "headline":"Produkt im Detail", "line":brief["title"], "visual":"product_detail"},
            {"scene":"offer", "seconds":5, "headline":"Angebot in CHF", "line":brief["merchant"], "visual":"product_and_offer"},
            {"scene":"cta", "seconds":7, "headline":"Zum Angebot", "line":"Produktlink in der Beschreibung oder QR scannen.", "visual":"product_and_link"},
        ]
    if brief.get("video_concept") == "product_showcase_main":
        return [
            {"scene":"hook", "seconds":3, "headline":"Das Produkt im Fokus", "line":brief["title"], "visual":"product_and_price"},
            {"scene":"detail", "seconds":5, "headline":"Genau hinschauen", "line":"Schau dir das Originalprodukt an.", "visual":"product_detail"},
            {"scene":"offer", "seconds":4, "headline":"Preis beim Händler", "line":brief["merchant"], "visual":"product_and_offer"},
            {"scene":"cta", "seconds":6, "headline":"Zum Produkt", "line":"DealRadar Schweiz · Produktlink in der Beschreibung.", "visual":"product_and_link"},
        ]
    return [
        {"scene":"hook", "seconds":4, "headline":"Lohnt sich der Kauf?",
         "line":brief["title"], "visual":"product_and_price"},
        {"scene":"detail", "seconds":5, "headline":"01 / Preis einordnen",
         "line":"Passt der Preis zu deinem Budget?", "visual":"price_and_product"},
        {"scene":"offer", "seconds":5, "headline":"02 / Vor dem Kauf",
         "line":"Lieferkosten und Rückgabe beim Händler prüfen.", "visual":"product_and_shopping_check"},
        {"scene":"cta", "seconds":4, "headline":"03 / Angebot ansehen",
         "line":"Produktlink in der Beschreibung. Preis kann sich ändern.", "visual":"product_offer_and_link"},
    ]

def creative_quality_hint(photo):
    """Advisory source-resolution proxy, never a publication decision."""
    try:
        with Image.open(photo) as source:
            w, h = source.size
        return {"source_resolution_score": min(100, round(100 * min(w, h) / 1080)),
                "target": 90, "advisory_only": True}
    except Exception:
        return {"source_resolution_score": None, "target": 90, "advisory_only": True}


def image_ad(brief, photo, price, target, scene="offer", script=None, *, premium=True):
    # An optional creative treatment must never introduce a new failure gate.
    if premium:
        try:
            return _image_ad(brief, photo, price, target, scene, script, premium=True)
        except Exception:
            pass
    return _image_ad(brief, photo, price, target, scene, script, premium=False)


def _image_ad(brief, photo, price, target, scene="offer", script=None, *, premium=False):
    template = _template(brief)
    dark, light, accent = PALETTES[template % 6]
    layout = template // 6
    # Original procedural studio backdrop, no third-party background assets.
    small = Image.new("RGB", (270, 480))
    pixels = small.load()
    cx = (0.38 + 0.06 * layout) * 270
    for y in range(480):
        for x in range(270):
            glow = max(0, 1 - (((x-cx)/220)**2 + ((y-190)/270)**2)**0.5)
            pixels[x,y] = tuple(round(a+(b-a)*glow) for a,b in zip(dark,light))
    canvas = small.resize((1080,1920), Image.Resampling.BICUBIC)
    if premium:
        # Fine studio lighting, not synthetic product imagery.
        vignette = Image.new("L", (270,480))
        vp = vignette.load()
        for y in range(480):
            for x in range(270):
                vp[x,y] = int(min(38, 38*((x-135)**2/135**2+(y-240)**2/240**2)/2))
        canvas.paste((0,0,0), (0,0,1080,1920), vignette.resize(canvas.size, Image.Resampling.BICUBIC))
    draw = ImageDraw.Draw(canvas)
    base = "/usr/share/fonts/truetype/dejavu/DejaVuSans"
    bold = lambda size: ImageFont.truetype(base + "-Bold.ttf", size)
    regular = lambda size: ImageFont.truetype(base + ".ttf", size)
    # TikTok-safe typography: no key text in the lower or right controls.
    draw.text((80,150), "DEALRADAR SCHWEIZ", font=bold(32), fill=accent)
    draw.text((80,195), "Werbung | Affiliate-Link", font=regular(30), fill="white")
    price_text = f"CHF {price:.2f}"
    def title_at(y, max_height, max_size=64):
        for size in range(max_size, 31, -2):
            f = bold(size)
            lines = _wrap(draw, brief["title"], f, 820)
            if len(lines)*(size+9) <= max_height:
                for i,line in enumerate(lines):
                    draw.text((80,y+i*(size+9)),line,font=f,fill="white")
                return
        raise ValueError("PRODUCT_TITLE_OVERFLOW")
    def asset_at(top,bottom):
        if photo is None:
            draw.rounded_rectangle((80,top,920,bottom),radius=40,outline=accent,width=3)
            label="ANGEBOT IN CHF"
            f=_fit(draw,label,bold,750,80)
            draw.text((120,(top+bottom)//2-50),label,font=f,fill=accent)
            return
        with Image.open(photo) as original:
            original=ImageOps.exif_transpose(original).convert("RGBA")
            if min(original.size)<400:
                raise ValueError("PRODUCT_PHOTO_TOO_SMALL")
            alpha=original.getchannel("A")
            if alpha.getextrema()[0]==0 and alpha.getbbox():
                original=original.crop(alpha.getbbox())
            product=ImageOps.contain(original,(840,bottom-top),Image.Resampling.LANCZOS)
            px=80+(840-product.width)//2
            py=top+(bottom-top-product.height)//2
            if premium:
                # Subtle studio depth, without changing any original product pixels.
                shadow = Image.new("RGBA", canvas.size, (0,0,0,0))
                mask = Image.new("L", canvas.size, 0)
                mask.paste(product.getchannel("A"), (px,py+12))
                mask = mask.filter(ImageFilter.GaussianBlur(16)).point(lambda v: v*22//100)
                shadow.putalpha(mask)
                canvas.paste(shadow, (0,0), shadow)
            canvas.paste(product,(px,py),product)
    def price_at(y,size=130):
        draw.text((80,y),price_text,font=_fit(draw,price_text,bold,820,size),fill=accent)
    def cta(y):
        draw.rounded_rectangle((80,y,920,y+116),radius=28,fill=accent)
        text="Auf DealRadar ansehen"
        draw.text((110,y+30),text,font=_fit(draw,text,bold,780,48),fill=dark)
    if script and brief.get("conversion_variant"):
        if photo is None:
            raise ValueError("PRODUCT_PHOTO_REQUIRED_FOR_VIDEO")
        entry = next(s for s in script if s["scene"] == scene)
        variant = brief["conversion_variant"]
        # The first frame shows the real item, its title and the verified CHF price.
        # No generic placeholder and no invented demonstration.
        if scene == "hook":
            if variant == "price_first":
                price_at(255,112)
                title_at(390,175,58)
                draw.rounded_rectangle((80,575,920,1405),radius=32,fill="#f6f5f3")
                asset_at(595,1385)
            else:
                draw.rounded_rectangle((80,255,920,1055),radius=32,fill="#f6f5f3" if variant == "product_first" else "#e6eff4")
                asset_at(275,1035)
                title_at(1075,195,58)
                price_at(1290,105)
        elif scene == "cta":
            from .campaign_purchase import purchase_path, draw_purchase_qr
            info = purchase_path(brief, brief.get("campaign_channel", "dy3ko4nveu0o"))
            title_at(265,185,58)
            draw.rounded_rectangle((80,465,920,1140),radius=32,fill="#f6f5f3")
            asset_at(485,1120)
            draw_purchase_qr(canvas,info["url"],80,1170,340)
            draw.text((440,1170),price_text,font=_fit(draw,price_text,bold,470,80),fill=accent)
            draw.text((440,1280),"QR scannen",font=bold(42),fill="white")
            draw.text((440,1340),"Zum Produkt",font=regular(38),fill="white")
            draw.text((440,1400),"Code "+info["code"],font=regular(32),fill=accent)
            draw.text((80,1525),"pmerich-ui.github.io/Radar/",font=regular(32),fill="white")
        else:
            draw.text((80,265),entry["headline"],font=_fit(draw,entry["headline"],bold,820,66),fill=accent)
            title_at(355,185,57)
            draw.rounded_rectangle((80,550,920,1220),radius=32,fill="#f6f5f3")
            asset_at(570,1200)
            price_at(1240,112)
            if scene == "offer":
                draw.text((80,1390),brief["merchant"],font=_fit(draw,brief["merchant"],regular,820,45),fill="white")
    elif script:
        # The actual storyboard drives every visible scene, not only a JSON log.
        entry = next(s for s in script if s["scene"] == scene)
        idx = script.index(entry)
        for i in range(len(script)):
            x = 80 + i*215
            draw.rounded_rectangle((x,245,x+196,254),radius=4,fill=accent if i<=idx else light)
        draw.text((80,285),entry["headline"],font=_fit(draw,entry["headline"],bold,840,68),fill=accent)
        title_at(390,180,60)
        # Every product-ad scene shows the exact rights-bound product asset.
        # Do not obscure or replace the product with a price/checklist panel.
        if photo is None:
            raise ValueError("PRODUCT_PHOTO_REQUIRED_FOR_VIDEO")
        if brief.get("video_concept") == "product_showcase_main":
            asset_at(570,1100)
            price_at(1125,96)
        else:
            asset_at(590,1080)
            price_at(1110,105)
        line_font=bold(46)
        lines=_wrap(draw,entry["line"],line_font,820)
        if len(lines)>3:
            line_font=regular(37)
            lines=_wrap(draw,entry["line"],line_font,820)
        for i,line in enumerate(lines[:4]):
            draw.text((80,1250+i*56),line,font=line_font,fill="white")
        if scene=="cta":
            cta(1460)
    elif scene=="hook":
        title_at(270,255,76)
        asset_at(570,1220)
        price_at(1260,138)
    elif scene=="detail":
        asset_at(280,1130)
        title_at(1170,208,62)
        price_at(1390,85)
    elif scene=="offer" and photo is not None and brief.get("image_purchase_url"):
        # The image itself carries a machine-readable exact product route.
        # Keep product proportion, price and CTA inside the mobile safe area.
        from .campaign_purchase import purchase_path, draw_purchase_qr
        from urllib.parse import parse_qs
        info = purchase_path(brief, parse_qs(urlsplit(brief["image_purchase_url"]).query)["src"][0])
        if (info["url"] != brief["image_purchase_url"] or info["code"] != brief.get("image_purchase_code")):
            raise ValueError("PURCHASE_ROUTE_MISMATCH")
        if brief.get("campaign_channel") == "erco227":
            title_at(270,175,58)
            draw.rounded_rectangle((80,460,920,1160),radius=34,fill="#f6f5f3")
            asset_at(480,1140)
        else:
            draw.rounded_rectangle((80,270,920,990),radius=34,fill="#f6f5f3")
            asset_at(290,970)
            title_at(1010,165,54)
        draw_purchase_qr(canvas,info["url"],80,1200,300)
        draw.text((400,1200),price_text,font=_fit(draw,price_text,bold,510,88),fill=accent)
        draw.text((400,1305),"QR scannen",font=bold(45),fill="white")
        draw.text((400,1365),"Zum Produkt",font=regular(39),fill="white")
        draw.text((400,1425),"Code "+info["code"],font=regular(35),fill=accent)
        draw.text((80,1520),"pmerich-ui.github.io/Radar/",font=regular(33),fill="white")
    elif scene=="offer" and photo is not None:
        # Product-first still ad: retain the entire authentic product photo,
        # enlarge it on a clean neutral studio panel; no invented product pixels.
        if brief.get("campaign_channel") == "erco227":
            title_at(270,175,58)
            draw.rounded_rectangle((80,460,920,1350),radius=34,fill="#f6f5f3")
            asset_at(480,1330)
            price_at(1370,94)
            cta(1495)
        else:
            draw.rounded_rectangle((80,270,920,1160),radius=34,fill="#f6f5f3")
            asset_at(290,1140)
            title_at(1190,165,54)
            price_at(1360,94)
            cta(1495)
    elif scene=="offer":
        price_at(260,152)
        title_at(450,208,60)
        asset_at(700,1260)
        cta(1330)
    elif scene=="cta":
        title_at(270,208,62)
        asset_at(530,1110)
        price_at(1150,124)
        cta(1340)
    else:
        raise ValueError("UNKNOWN_SCENE")
    canvas.save(target)
    with Image.open(target) as rendered:
        rendered.verify()
    with Image.open(target) as rendered:
        rendered.load()
        if rendered.format != "PNG" or rendered.size != (1080,1920) or rendered.mode != "RGB":
            raise ValueError("IMAGE_TECHNICAL_QA_FAILED")
        if all(lo == hi for lo,hi in rendered.getextrema()):
            raise ValueError("IMAGE_BLANK")


def produce(manifest, output):
    manifest = Path(manifest).resolve()
    brief = json.loads(manifest.read_text(encoding="utf-8"))
    photo, audio, price = validate(brief, manifest.parent)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(json.dumps({"renderer_version": 24, "brief": brief}, sort_keys=True).encode()).hexdigest()[:24]
    png, mp4 = output / f"{key}.png", output / f"{key}.mp4"
    report = output / f"{key}.json"
    if report.exists():
        previous = json.loads(report.read_text())
        if png.is_file() and _digest(png) == previous.get("image_sha256") and (
                not previous.get("video") or (mp4.is_file() and _digest(mp4) == previous.get("video_sha256"))):
            return previous
    image_ad(brief, photo, price, png)
    quality_hint = creative_quality_hint(photo)
    from .creative_optimizer import assess
    image_quality = assess(brief, quality_hint)
    if audio is None:
        result = {"id": key, "image": png.name, "image_sha256": _digest(png), "video": None,
                  "creative_quality": image_quality, "status": "IMAGE_EVIDENCE_PENDING", "video_status": "AUDIO_EVIDENCE_MISSING", "publishable": False}
        report.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result
    if photo is None:
        result = {"id": key, "image": png.name, "image_sha256": _digest(png), "video": None,
                  "creative_quality": image_quality, "status": "IMAGE_EVIDENCE_PENDING", "video_status": "PRODUCT_PHOTO_REQUIRED_FOR_VIDEO", "publishable": False}
        report.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result
    script = purchase_script(brief, price) if brief.get("video_concept") in ("purchase_check", "product_showcase", "product_showcase_main") else None
    durations = tuple(s["seconds"] for s in script) if script else (3,4,5,3)
    # Four independently composed scenes; no invented product angles.
    import tempfile
    with tempfile.TemporaryDirectory(dir=output) as work:
        frames = []
        used_assets = set()
        for index, scene in enumerate(("hook","detail","offer","cta")):
            frame = Path(work) / f"{index}.png"
            scene_photo = photo
            # Optional actual merchant lifestyle/detail photographs, individually hash- and rights-bound.
            asset_kind = "lifestyle" if scene == "hook" else "macro" if scene == "detail" else None
            if asset_kind and brief.get(asset_kind + "_rights_evidence"):
                try:
                    scene_photo = _local_asset(manifest.parent, brief.get(asset_kind + "_photo", ""),
                                               brief.get(asset_kind + "_sha256"))
                    image_ad(brief, scene_photo, price, frame, scene=scene, script=script)
                    used_assets.add(asset_kind)
                except Exception:
                    image_ad(brief, photo, price, frame, scene=scene, script=script)
            else:
                image_ad(brief, photo, price, frame, scene=scene, script=script)
            frames.append(frame)
        args = ["ffmpeg","-nostdin","-v","error","-y"]
        for frame in frames:
            args += ["-loop","1","-framerate","24","-i",str(frame)]
        args += ["-stream_loop","-1","-i",str(audio)]
        # Optional rights-cleared recorded narration with matching timed captions.
        voice = None
        if brief.get("voice_rights_evidence"):
            try:
                voice = _local_asset(manifest.parent, brief.get("voice", ""), brief.get("voice_sha256"))
            except (OSError, ValueError):
                voice = None
        if voice:
            args += ["-i",str(voice)]
        filters = []
        for i, duration in enumerate(durations):
            filters.append(f"[{i}:v]scale=2160:3840,zoompan=z='1+0.018*sin(PI*on/{duration*24})':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=1080x1920:fps=24,trim=duration={duration},setpts=PTS-STARTPTS,setsar=1[v{i}]")
        filters.append("[v0][v1][v2][v3]concat=n=4:v=1:a=0[out]")
        audio_map = "4:a:0"
        if voice:
            filters.append("[4:a]volume=0.16[music];[5:a]highpass=f=80,acompressor=threshold=0.125:ratio=3,apad[voice];[music][voice]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.85[aout]")
            audio_map = "[aout]"
        args += ["-filter_complex_threads","1","-filter_complex",";".join(filters),"-map","[out]","-map",audio_map,"-t",str(sum(durations)),"-c:v","libx264","-preset","fast","-crf","19","-pix_fmt","yuv420p","-c:a","aac","-movflags","+faststart","-threads","2",str(mp4)]
        from .video_provider_pool import route
        routing = route(frames,durations,audio,voice,24,mp4,
                        lambda: subprocess.run(args,check=True,timeout=180))
    qa = inspect(mp4)
    result = {"id": key, "image": png.name, "video": mp4.name, "image_sha256": _digest(png),
              "video_sha256": _digest(mp4), "product_photo_sha256": _digest(photo), "product_photo_scenes": len(frames), "technical_qa": qa, "video_provider": routing["provider"], "storyboard": script, "provider_attempts": routing["attempts"], "provider_checks": routing["checks"],
              "creative_quality": assess(brief, quality_hint, script, qa, voice, "lifestyle" in used_assets, "macro" in used_assets), "status": "EXTERNAL_EVIDENCE_PENDING" if qa["status"] == "TECHNICAL_PASS" else "BLOCKED",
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
