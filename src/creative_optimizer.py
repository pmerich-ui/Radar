"""Zero-cost optional creative improvements. No publication decisions."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess

def narration(brief, root, key):
    """Prefer provisioned German Piper model; never download or call paid APIs."""
    try:
        engine = shutil.which("piper")
        model = os.environ.get("DEALRADAR_PIPER_DE_MODEL")
        if os.environ.get("DEALRADAR_PIPER_LICENSE_CONFIRMED") != "1" or not engine or not model or not Path(model).is_file():
            return None
        from decimal import Decimal
        price = Decimal(str(brief["price"]))
        francs = int(price)
        cents = int((price-francs)*100)
        text = f"Ein Angebot für {francs} Franken"
        if cents:
            text += f" und {cents} Rappen"
        text += ". Schau dir das Produkt an. Den aktuellen Preis und die Lieferbedingungen findest du beim Händler. Zum Angebot über DealRadar Schweiz."
        path = Path(root)/("voice-"+key[:16]+".wav")
        subprocess.run([engine,"--model",model,"--output_file",str(path)],input=text,
                       text=True,check=True,capture_output=True,timeout=30)
        if path.stat().st_size < 1000:
            return None
        duration = float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(path)],text=True,timeout=10))
        if not 0 < duration <= 17:
            return None
        return {"voice":path.name,"voice_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                "voice_rights_evidence":"local_model_operator_confirmed_license"}
    except Exception:
        return None

def assess(brief, resolution, script=None, technical=None, voice=False, lifestyle=False, macro=False):
    """Observable proxies only. Unknown subjective qualities are not invented."""
    try:
        source = resolution.get("source_resolution_score")
        parts = {
            "image_resolution": None if source is None else round(source*25/100),
            "product_evidence": 20 if brief.get("photo_sha256") else 0,
            "scene_structure": (15 if len(script)==4 else 0) if script else None,
            "audio_technical": (10 if technical.get("status")=="TECHNICAL_PASS" else 0) if technical else None,
            "hook_structure": (10 if script[0].get("visual")=="product_and_price" else 0) if script else None,
            "purchase_cta": 10 if brief.get("image_purchase_url") else 0,
            "price_and_link_fields": 10 if brief.get("price") and brief.get("affiliate_url") else 0,
        }
        weights = dict(zip(parts,(25,20,15,10,10,10,10)))
        measured = sum(weights[k] for k,v in parts.items() if v is not None)
        return {"target":90,"advisory_only":True,"proxy_points":sum(v for v in parts.values() if v is not None),
                "measured_max":measured,"components":parts,"voice_present":bool(voice),
                "lifestyle_asset_used":bool(lifestyle),"macro_asset_used":bool(macro),
                "unmeasured":["voice_naturalness","visual_realism","persuasiveness","actual_product_demonstration"],
                "recommendations":[label for condition,label in [(source is None or source<90,"prefer_higher_resolution_original"),(not voice,"prefer_licensed_local_neural_voice"),(not lifestyle,"seek_rights_cleared_lifestyle_asset"),(not macro,"seek_rights_cleared_detail_asset")] if condition]}
    except Exception:
        return {"target":90,"advisory_only":True,"status":"UNAVAILABLE"}
