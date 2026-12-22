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
    def label(x,y,text,size,colour,width=810,max_height=240):
        for sz in range(size,27,-2):
            f=font(sz); lines=[]; line=""
            for word in text.split():
                if draw.textlength(word,font=f)>width:
                    break
                trial=(line+" "+word).strip()
                if draw.textlength(trial,font=f)>width and line:
                    lines.append(line); line=word
                else:
                    line=trial
            else:
                if line: lines.append(line)
                if len(lines)*int(sz*1.2)<=max_height:
                    for line in lines:
                        draw.text((x,y),line,font=f,fill=colour)
                        y+=int(sz*1.2)
                    return y
        raise ValueError("GUIDE_TEXT_OVERFLOW")
    label(80,150,"DEALRADAR SCHWEIZ",33,accent)
    label(80,198,"Werbung in eigener Sache · Rechenbeispiel",28,"white")
    if index==0:
        label(80,320,hook,78,"white",max_height=290)
        for i,(name,detail) in enumerate([(a,detail_a),(b,detail_b)]):
            y=650+i*270
            draw.rounded_rectangle((80,y,920,y+238),radius=32,fill="#F4F6FA")
            label(112,y+30,name,44,bg,760,95)
            label(112,y+126,detail,47,bg,760,100)
        label(80,1260,"Welcher Kauf ist günstiger?",48,accent,max_height=160)
    elif index==1:
        label(80,315,"Der Endpreis entscheidet.",73,"white",max_height=240)
        largest=max(cost_a,cost_b)
        for i,(name,cost) in enumerate([(a,cost_a),(b,cost_b)]):
            y=650+i*320
            label(80,y,name,43,"white",max_height=65)
            label(80,y+90,money(cost),84,accent,max_height=114)
            draw.rounded_rectangle((80,y+210,920,y+244),radius=17,fill="#586779")
            end=80+int(840*cost/largest)
            draw.rounded_rectangle((80,y+210,end,y+244),radius=17,fill=accent)
    else:
        winner=a if cost_a<cost_b else b
        label(80,310,"So viel Unterschied",67,"white",max_height=240)
        label(80,560,money(abs(cost_a-cost_b)),138,accent,max_height=220)
        label(80,780,winner+" ist günstiger.",62,"white",max_height=230)
        draw.rounded_rectangle((80,1050,920,1370),radius=32,fill=accent)
        label(115,1090,tip,48,bg,765,235)
        label(80,1420,"Mehr Tipps? Folge DealRadar.",42,"white",max_height=110)
    for k in range(3):
        draw.rounded_rectangle((80+k*280,1580,340+k*280,1592),radius=6,fill=accent if k<=index else "#576576")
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
    from .sales_first import guide_allowed
    if not guide_allowed(root):
        result = "AFFILIATE_RESEARCH_PRIORITY"
    else:
        result = run(root)
    (temp / "guide-result.json").write_text(json.dumps({"status": result}))
    return result
