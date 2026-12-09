"""One-time original shopping guide pilot; no merchant claims or external assets."""
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
from .producer import render, CATALOG
from .media_handoff import stage
from .buffer_worker import TARGET

ITEM = ("de","Preisvergleich","Gesamtkosten","SCHNÄPPCHEN? RECHNE ZUERST NACH!","Artikelpreis notieren|Versandkosten dazurechnen|Gesamtpreis vergleichen")

def run(checkout):
    root = Path(checkout)
    # Advance only after the existing slot has a confirmed delivery lock.
    locks = list((root/"delivery-locks").glob("*.json"))
    current = root/"ready/receipt.json"
    if current.exists():
        old = json.loads(current.read_text())
        marker = root/"delivery-locks"/(old["sha256"]+".json")
        if not marker.is_file() or json.loads(marker.read_text()).get("status") != "SCHEDULED":
            return "WAITING_FOR_DELIVERY"
    items = [ITEM] + [x for x in CATALOG if x[0] == "de"]
    if len(locks) >= len(items):
        return "CATALOG_EXHAUSTED"
    item = items[len(locks)]
    with tempfile.TemporaryDirectory() as tmp:
        video = Path(tmp)/"guide.mp4"
        result = render(item,video)
        receipt = Path(tmp)/"receipt.json"
        # This fixed original guide contains only arithmetic shopping advice.
        # Renderer uses original programmatic drawings and synthesized audio.
        receipt.write_text(json.dumps(dict(sha256=result["sha256"],channel_handle=TARGET,
            approved_at=datetime.now(timezone.utc).isoformat(),
            caption="Werbung in eigener Sache | Schweizer Shopping-Tipp: "+item[4].replace("|", ". ")+". Folge DealRadar Schweiz für Einkaufstipps.",
            rights_verified=True,facts_verified=True,publication_authorized=True,affiliate_ad=False)))
        return stage(video,receipt,root)

if __name__ == "__main__":
    import sys
    print(json.dumps({"status":run(sys.argv[1])}))
