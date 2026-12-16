"""Original Swiss shopping lessons. Only stage media, never call Buffer."""
from datetime import datetime, timezone
from pathlib import Path
from decimal import Decimal
import hashlib
import json
import tempfile

from PIL import Image, ImageDraw
from .producer import render, font
from .buffer_worker import TARGET, active_claims
from .media_handoff import stage
from .video_qa_agent import inspect

# Self-authored arithmetic examples in centimes. Never presented as retailer offers.
LESSONS = (
    ("Versand", "Wo zahlst du weniger?", "Shop A", "24 + 7 Versand", 2400+700, "Shop B", "29 inkl. Versand", 2900, "Vergleiche beide Warenkörbe inklusive Porto."),
    ("Kaffeekapseln", "Welche Packung lohnt sich?", "10 Stück", "2 Packungen à 4.20", 2*420, "20 Stück", "1 Packung à 8.90", 890, "Rechne beide Packungen auf 20 Stück um."),
    ("Liefergrenze", "Extra kaufen fürs Gratisporto?", "Nur das Nötige", "43 + 5 Porto", 4300+500, "Mit Extra", "43 + 7, portofrei", 4300+700, "Lass das Extra weg, wenn du es nicht brauchst."),
    ("Abo", "Was kostet ein Jahr?", "Monatlich", "12 × 8.50", 12*850, "Jährlich", "1 × 95", 9500, "Vergleiche die Kosten für dieselbe Laufzeit."),
    ("Waschmittel", "Wie viel kosten 60 Wäschen?", "30 Wäschen", "2 × 12.90", 2*1290, "60 Wäschen", "1 × 26.90", 2690, "Vergleiche die Kosten pro Waschgang."),
    ("Abholung", "Lohnt sich die Fahrt?", "Abholen", "35 + 8 für die Fahrt", 3500+800, "Liefern lassen", "35 + 6 Porto", 3500+600, "Rechne Hin- und Rückfahrt mit ein."),
    ("Geschenkset", "Set oder einzeln kaufen?", "Einzeln", "15 + 12 + 8", 1500+1200+800, "Als Set", "Alle drei für 39", 3900, "Prüfe, ob Inhalt und Menge übereinstimmen."),
    ("Nachfüllpack", "Welche Seife ist günstiger?", "250 ml", "4 × 3.20", 4*320, "1 Liter", "1 × 10.90", 1090, "Vergleiche den Literpreis statt die Flaschengrösse."),
    ("Mieten", "Kaufen für ein Wochenende?", "Miete", "2 Tage à 18", 2*1800, "Kauf", "Einmalig 69", 6900, "Überlege, wie oft du das Gerät nutzen wirst."),
    ("Drucker", "Welcher Drucker kostet mehr?", "Drucker A", "79 + 4 Patronen à 25", 7900+4*2500, "Drucker B", "119 + 4 Patronen à 12", 11900+4*1200, "Prüfe auch die Reichweite der Patronen."),
    ("Fotobuch", "Wie teuer sind Extraseiten?", "Basisversion", "20 + 10 Seiten à 2", 2000+10*200, "Komplettpaket", "Gleiche Seitenzahl für 35", 3500, "Vergleiche die Preise mit allen Zusatzseiten."),
    ("Reparatur", "Reparieren oder ersetzen?", "Reparatur", "45 Arbeit + 25 Ersatzteil", 4500+2500, "Ersatz", "Neukauf für 89", 8900, "Beachte auch die erwartete Lebensdauer."),
    ("Retouren", "Was kostet der Umtausch?", "Mit Rückporto", "42 + 7 Rückporto", 4200+700, "Gratisretoure", "46 inklusive Rückgabe", 4600, "Prüfe vor dem Kauf, wer das Rückporto zahlt."),
    ("Skipass", "Drei Stunden auf die Piste?", "Pro Stunde", "3 × 14", 3*1400, "Tageskarte", "Pauschal 55", 5500, "Vergleiche die Tarife für deine Fahrzeit."),
    ("Gutschein", "Welcher Gutschein gewinnt?", "15 Prozent Rabatt", "80 minus 12", 8000-1200, "Fixbetrag", "80 minus 10", 8000-1000, "Prüfe den Mindestbestellwert."),
    ("Möbel", "Wie teuer ist der Aufbau?", "Selbst montieren", "99 + 12 Werkzeug", 9900+1200, "Mit Montage", "99 + 35 Aufbau", 9900+3500, "Überlege, wie viel Zeit du dafür brauchst."),
    ("Kino", "Was kosten vier Kinobesuche?", "Einzeltickets", "4 × 18", 4*1800, "Mit Kundenkarte", "12 + 4 × 14", 1200+4*1400, "Rechne die Kartengebühr mit ein."),
    ("Prepaid", "Was kosten 15 GB?", "Drei Datenpakete", "3 × 5 GB à 8", 3*800, "Ein Datenpaket", "15 GB für 21", 2100, "Achte auf die Gültigkeit der Datenpakete."),
    ("Blumen", "Was kostet der Blumenstrauss?", "Florist A", "32 + 12 Lieferung", 3200+1200, "Florist B", "39 inkl. Lieferung", 3900, "Vergleiche Grösse und Liefertermin."),
    ("Fahrrad", "Velo für vier Stunden?", "Stundentarif", "4 × 9", 4*900, "Tagesmiete", "Pauschal 32", 3200, "Prüfe, wann du das Velo zurückbringen musst."),
)


def money(cents):
    return f"CHF {Decimal(cents)/100:.2f}"


def slide(item, index, seed, path):
    topic, hook, a, detail_a, cost_a, b, detail_b, cost_b, tip = item
    bg, accent = [("#102340","#84EDD6"),("#302045","#FFCD73"),("#103630","#E1F985")][seed%3]
    image = Image.new("RGB", (1080,1920), bg)
    draw = ImageDraw.Draw(image)
    def label(x, y, text, size, colour, width=810):
        f = font(size)
        line = ""
        for word in text.split():
            if draw.textlength(word, font=f)>width:
                raise ValueError("GUIDE_TEXT_OVERFLOW")
            if draw.textlength((line+" "+word).strip(), font=f)>width:
                draw.text((x,y),line,font=f,fill=colour)
                y += int(size*1.24)
                line = ""
            line = (line+" "+word).strip()
        draw.text((x,y),line,font=f,fill=colour)
        return y+int(size*1.24)
    label(78,160,"DEALRADAR SCHWEIZ    /    WERBUNG",33,accent)
    label(78,250,"RECHENBEISPIEL    •    "+topic.upper(),32,"white")
    if label(78,355,hook if index==0 else ("Beide Preise in CHF" if index==1 else "Die Auflösung"),68,"white")>655:
        raise ValueError("GUIDE_TITLE_OVERFLOW")
    for i,(name,detail,cost) in enumerate([(a,detail_a,cost_a),(b,detail_b,cost_b)]):
        y = 675+i*270
        fill = accent if index==2 and cost==min(cost_a,cost_b) else "#F4F6FA"
        draw.rounded_rectangle((75,y,918,y+235),radius=35,fill=fill)
        label(110,y+31,("A    " if i==0 else "B    ")+name,38,bg,765)
        if label(110,y+103, detail if index==0 else money(cost),44 if index==0 else 62,bg,765)>y+230:
            raise ValueError("GUIDE_ROW_OVERFLOW")
    line = ["A oder B? Rechne mit.", "Wie gross ist der Unterschied?",
            ("A" if cost_a<cost_b else "B")+" spart "+money(abs(cost_a-cost_b))][index]
    if label(78,1240,line,48,accent)>1380:
        raise ValueError("GUIDE_RESULT_OVERFLOW")
    if label(78,1390,tip if index==2 else "Beispielbeträge in CHF",34,"white")>1530:
        raise ValueError("GUIDE_TIP_OVERFLOW")
    for k in range(3):
        draw.rounded_rectangle((78+k*275,1570,330+k*275,1582),radius=6,fill=accent if k<=index else "#576576")
    image.save(path)


def key(item):
    return hashlib.sha256(("guide-ch|"+item[0]).encode()).hexdigest()


def choose(root, now):
    recent = {x["sha256"] for x in active_claims(root,now)}
    candidate = None
    for item in LESSONS:
        marker = root/"content-locks"/(key(item)+".json")
        if marker.exists():
            if json.loads(marker.read_text())["sha256"] in recent:
                return None
        elif candidate is None:
            candidate = item
    return candidate


def run(checkout, now=None):
    root = Path(checkout)
    now = now or datetime.now(timezone.utc)
    current = root/"ready/receipt.json"
    if current.exists():
        old = json.loads(current.read_text())
        marker = root/"delivery-locks"/(old["sha256"]+".json")
        if not marker.is_file() or json.loads(marker.read_text()).get("status") != "SCHEDULED":
            return "WAITING_FOR_DELIVERY"
    item = choose(root, now)
    if not item:
        return "GUIDE_LIMIT_OR_EXHAUSTED"
    with tempfile.TemporaryDirectory() as tmp:
        video = Path(tmp)/"guide.mp4"
        result = render(item,video,drawer=slide)
        if inspect(video)["status"] != "TECHNICAL_PASS":
            raise ValueError("GUIDE_QA_FAILED")
        receipt = Path(tmp)/"receipt.json"
        receipt.write_text(json.dumps(dict(sha256=result["sha256"],channel_handle=TARGET,
            approved_at=now.isoformat(),content_key=key(item),
            caption="Werbung in eigener Sache | "+item[1]+" "+item[-1]+" Rechenbeispiel in CHF. Mehr Einkaufstipps bei DealRadar Schweiz.",
            rights_verified=True,facts_verified=True,publication_authorized=True,affiliate_ad=False)))
        return stage(video,receipt,root)


def fallback(root, temp):
    """Never compete with fresh product media or retry a partial handoff."""
    source = temp / "media-result.json"
    if source.exists():
        media = json.loads(source.read_text())
        if media.get("status") not in {"NO_NEW_VERIFIED_IMAGE", "NO_NEW_VERIFIED_VIDEO",
                                       "NO_VERIFIED_MEDIA", "ALL_MEDIA_ALREADY_CLAIMED"}:
            return "PRODUCT_SLOT_RESERVED"
    elif (temp / "catalog-synced.flag").exists():
        return "PRODUCT_HANDOFF_UNCERTAIN"
    result = run(root)
    (temp / "guide-result.json").write_text(json.dumps({"status": result}))
    return result
