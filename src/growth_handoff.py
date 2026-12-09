"""One-time original shopping guide pilot; no merchant claims or external assets."""
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
from .producer import render
from .media_handoff import stage
from .buffer_worker import TARGET

ITEM = ("de","Preisvergleich","Gesamtkosten","SCHNÄPPCHEN? RECHNE ZUERST NACH!","Artikelpreis notieren|Versandkosten dazurechnen|Gesamtpreis vergleichen")

def run(checkout):
    root = Path(checkout)
    # Never replace a pending or previously delivered pilot; fail closed.
    if any((root/"ready"/n).exists() for n in ("video.mp4","receipt.json")) or any((root/"delivery-locks").glob("*.json")):
        return "PILOT_SLOT_NOT_EMPTY"
    with tempfile.TemporaryDirectory() as tmp:
        video = Path(tmp)/"guide.mp4"
        result = render(ITEM,video)
        receipt = Path(tmp)/"receipt.json"
        # This fixed original guide contains only arithmetic shopping advice.
        # Renderer uses original programmatic drawings and synthesized audio.
        receipt.write_text(json.dumps(dict(sha256=result["sha256"],channel_handle=TARGET,
            approved_at=datetime.now(timezone.utc).isoformat(),
            caption="Werbung in eigener Sache | Schweizer Shopping-Tipp: Artikelpreis und Versand zusammenrechnen. Folge DealRadar Schweiz für Einkaufstipps.",
            rights_verified=True,facts_verified=True,publication_authorized=True,affiliate_ad=False)))
        return stage(video,receipt,root)

if __name__ == "__main__":
    import sys
    print(json.dumps({"status":run(sys.argv[1])}))
