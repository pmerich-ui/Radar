from __future__ import annotations
import hashlib, json, math, os, sqlite3, subprocess, tempfile, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W,H,FPS=1080,1920,30
CATALOG=[
("de","Beauty-Gadget","Live-Demo","DAS SOLL WIRKLICH FUNKTIONIEREN?!","Vorher-Nachher kritisch prüfen|Echte Bewertungen vergleichen|Preis und Rückgabe checken"),
("de","Küchen-Gadget","Problem-Lösung","ICH BRAUCHE DAS ... ODER DOCH NICHT?","Zeig zuerst das Alltagsproblem|Prüfe ob das Gadget hilft|Vergleiche den echten Endpreis"),
("de","Unboxing","Erwartung-Realität","BESTELLT VS. GELIEFERT!","Produktbilder kritisch prüfen|Grösse und Material kontrollieren|Rücksendung vorher klären"),
("de","Geschenk-Idee","Überraschung","DAS GESCHENK SIEHT TEUER AUS!","Nutzen statt Hype prüfen|Alternativen vergleichen|Budgetgrenze einhalten"),
("de","Preisvergleich","Rabatt-Falle","70 % RABATT?! Wirklich?","Alter Preis ist nicht Marktpreis|Vergleiche mehrere Shops|Prüfe den Endpreis"),
("de","Gratis Versand","Versand-Falle","GRATIS VERSAND ... ab 99 Franken?!","Mindestbestellwert beachten|Keine unnötigen Extras kaufen|Gesamtpreis vergleichen"),
("de","Black Friday","Kauf-Panik","BLACK FRIDAY: Kauf nicht blind!","Preisentwicklung prüfen|Wunschliste statt Impulskauf|Rückgaberegeln lesen"),
("de","Smartphone-Deal","Angebots-Check","HANDY 50 % BILLIGER? Moment!","Modell und Speicher vergleichen|Refurbished oder neu prüfen|Garantie und Versand beachten"),
("de","Schein-Schnäppchen","Shopping-Comedy","ICH HABE 200 FRANKEN GESPART ...","Rabatt ist keine Ersparnis ohne Bedarf|Nicht vom Countdown treiben lassen|Preis mit Alternativen vergleichen"),
("en","Smartphone deals","total cost","A cheap phone can cost more","Compare checkout total|Check warranty terms|Read return conditions"),
("de","Smartphone-Angebote","Endpreis","Handy-Schnäppchen? Achtung!","Endpreis inklusive Versand prüfen|Garantiebedingungen lesen|Rücksendekosten vergleichen"),
("en","Robot vacuums","maintenance","The hidden cost of robot vacuums","Check replacement brushes|Compare filter costs|Verify parts availability"),
("de","Saugroboter","Folgekosten","Saugroboter: Der Preis ist nicht alles","Kosten für Filter vergleichen|Ersatzteile prüfen|Garantie beachten"),
("en","Laptop shopping","upgrades","Before buying a laptop","Check memory upgrades|Compare storage options|Check repair and warranty terms"),
("de","Laptops","Aufrüstung","Laptop kaufen? Diese Punkte zählen","Erweiterbaren RAM prüfen|SSD-Varianten vergleichen|Garantiebedingungen beachten"),
("en","Headphones","fit","Earbuds: Three checks","Check device compatibility|Review fit and comfort|Check return rules"),
("de","Kopfhörer","Kompatibilität","Kopfhörer: Nicht blind kaufen","Gerätekompatibilität prüfen|Passform vergleichen|Rückgabebedingungen lesen"),
("en","Coffee machines","maintenance","Coffee machine deal?","Compare supply prices|Check maintenance costs|Review warranty terms"),
("de","Kaffeemaschinen","Unterhalt","Kaffeemaschine im Angebot?","Kosten für Entkalkung prüfen|Kaffee- und Filterpreise vergleichen|Wartungsbedarf prüfen"),
("en","Gaming bundles","components","Is the bundle actually cheaper?","Check each included item|Compare digital and physical games|Calculate the checkout total"),
("de","Konsolen-Bundles","Einzelpreise","Konsolen-Bundle: Guter Deal?","Einzelpreise vergleichen|Digitale und physische Spiele unterscheiden|Gesamtkosten berechnen"),
("en","Power banks","charging","Don't buy a power bank blind","Check the watt-hour rating|Review device compatibility|Verify safety certifications"),
("de","Powerbanks","Sicherheit","Powerbank kaufen? Achtung!","Wattstunden-Angabe prüfen|Anschlusskompatibilität prüfen|Sicherheitsangaben kontrollieren"),
("en","Running shoes","sizing","Buying running shoes online?","Check the brand's size guide|Compare return shipping fees|Review worn-item return rules"),
("de","Laufschuhe","Grösse","Schuhe online? Vermeide diese Fehler","Grössentabelle prüfen|Rücksendekosten vergleichen|Bedingungen für Anproben lesen"),
("en","Routers","updates","A cheap router is not always a deal","Verify update support|Confirm ISP compatibility|Check security settings"),
("de","Router","Updates","Router-Schnäppchen? Sicherheit zuerst","Sicherheitsupdates prüfen|Provider-Kompatibilität kontrollieren|Anschlüsse vergleichen"),
("en","Washing machines","energy","Compare more than the sticker price","Compare energy consumption|Check delivery and installation fees|Ask about removal costs"),
("de","Waschmaschinen","Betriebskosten","Waschmaschinen richtig vergleichen","Energieverbrauch prüfen|Liefer- und Montagekosten vergleichen|Altgeräteentsorgung beachten"),
("en","SSD storage","compatibility","Before buying a new SSD","Check the interface|Check physical form factor|Compare warranty coverage"),
("de","SSDs","Einbau","SSD-Angebote richtig prüfen","Schnittstelle kontrollieren|Baugrösse prüfen|Garantie vergleichen"),
("en","Monitors","display","Three monitor checks","Compare resolution at screen size|Check refresh rate and ports|Read pixel return terms"),
("de","Monitore","Bildschirm","Monitor im Angebot?","Auflösung prüfen|Bildfrequenz und Anschlüsse kontrollieren|Rückgabe bei Pixelfehlern prüfen"),
["de","Bürostühle","Ergonomie","Bürostuhl kaufen?","Sitzhöhe prüfen|Verstellbare Rückenlehne vergleichen|Rückgabebedingungen lesen"],
["de","Drucker","Verbrauchskosten","Drucker: Was kostet der Betrieb?","Patronenpreise vergleichen|Reichweite prüfen|Duplexfunktion kontrollieren"],
["de","Koffer","Abmessungen","Koffer vor dem Kauf prüfen","Aussenmasse messen|Leergewicht vergleichen|Rollen und Griffe prüfen"],
["de","Fahrradbeleuchtung","Kompatibilität","Velolicht richtig auswählen","Befestigung prüfen|Akkulaufzeit vergleichen|Zulässigkeit kontrollieren"],
["de","Luftreiniger","Filter","Luftreiniger: Filterkosten beachten","Raumgrösse prüfen|Ersatzfilterpreise vergleichen|Geräuschangaben lesen"],
["de","Werkzeug","Akkusystem","Akkuwerkzeug im Angebot?","Akkusystem vergleichen|Lieferumfang prüfen|Ersatzakkupreise beachten"],
["de","Matratzen","Rückgabe","Matratze online kaufen?","Masse kontrollieren|Probeschlafbedingungen lesen|Rücktransport klären"],
["de","Zahnbürsten","Ersatzköpfe","Elektrische Zahnbürste vergleichen","Passende Bürstenköpfe prüfen|Ersatzkopfpreise vergleichen|Ladezubehör kontrollieren"]
]
FONTS=["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf","/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
PALETTES=[("#071c2a","#13dcc0"),("#21112f","#ffc25b"),("#142725","#8bea9c"),("#251928","#ff9fbf")]
def font(size,bold=True):return ImageFont.truetype(FONTS[0 if bold else 1],size)
def split_lines(d,txt,ft,width):
    lines=[]; current=""
    for word in txt.split():
        option=(current+" "+word).strip()
        if d.textbbox((0,0),option,font=ft)[2]>width and current:lines.append(current);current=word
        else:current=option
    lines.append(current);return lines
def write(d,txt,x,y,width,size,color,bold=True):
    ft=font(size,bold)
    for line in split_lines(d,txt,ft,width):
        d.text((x,y),line,font=ft,fill=color);y+=int(size*1.32)
    return y
def slide(item,i,seed,path):
    """Render an original illustrated shopping scene, not a text-only slide."""
    from .visuals import frame
    im=Image.new("RGB",(W,H))
    frame(im,item,i,seed)
    im.save(path)

def music(path,seconds,seed):
    """Original royalty-free-in-project instrumental; no external audio assets."""
    rate=22050
    tempo=112
    beat=60/tempo
    root=[110,123.47,130.81,146.83][seed%4]
    with wave.open(str(path),"wb") as wf:
        wf.setnchannels(1);wf.setsampwidth(2);wf.setframerate(rate)
        chunk=bytearray()
        for n in range(rate*seconds):
            t=n/rate; phase=t%beat; eighth=t%(beat/2)
            bar=int(t/(beat*4))%4
            base=root*[1,1.1892,1.3348,1.1225][bar]
            kick=.16*math.sin(2*math.pi*(48*phase+13*(1-math.exp(-phase*34))/34))*math.exp(-phase*17)
            bass=.11*math.sin(2*math.pi*base*t)*min(1,phase/.025)*math.exp(-phase*3)
            chord=sum(math.sin(2*math.pi*base*r*t) for r in (2,2.3784,2.9966))/3
            pad=.045*chord*min(1,phase/.05)*math.exp(-phase*1.2)
            tick=.026*(math.sin(2*math.pi*4271*t)+math.sin(2*math.pi*6137*t))*math.exp(-eighth*65)
            val=(kick+bass+pad+tick)*min(1,t/.025)*min(1,(seconds-t)/.16)
            chunk.extend(int(max(-.9,min(.9,val))*32767).to_bytes(2,"little",signed=True))
        wf.writeframes(chunk)
def validate(p):
    data=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration:stream=codec_name,codec_type,width,height,r_frame_rate,pix_fmt","-of","json",str(p)],text=True))
    v=next(x for x in data["streams"] if x.get("codec_type")=="video")
    duration=float(data["format"]["duration"]);n,d=map(int,v["r_frame_rate"].split("/"))
    if (v["width"],v["height"])!=(1080,1920) or v["codec_name"]!="h264" or v["pix_fmt"]!="yuv420p" or not 23<=n/d<=60 or not 15<=duration<=30:raise ValueError("Video QA failed")
    digest=hashlib.sha256(p.read_bytes()).hexdigest()
    return {"fps":n/d,"duration":duration,"width":1080,"height":1920,"sha256":digest}
def render(item,path,*,drawer=slide):
    key="|".join(map(str,item));seed=int(hashlib.sha256(key.encode()).hexdigest()[:8],16)
    with tempfile.TemporaryDirectory() as folder:
        t=Path(folder);images=[t/f"{i}.png" for i in range(3)]
        for i,img in enumerate(images):drawer(item,i,seed,img)
        durations=(3,5,8)
        total=sum(durations)
        audio=t/"original.wav";music(audio,total,seed)
        cmd=["ffmpeg","-hide_banner","-loglevel","error","-y"]
        for p in images:cmd+=["-i",str(p)]
        cmd+=["-i",str(audio)]
        # Immediate hook, early cut, gentle centred movement without clipping captions.
        f=";".join([f"[{i}:v]scale=2160:3840,zoompan=z='1+0.022*sin(PI*on/{duration*30})':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={duration*30}:s=1080x1920:fps=30,setsar=1,setpts=PTS-STARTPTS[v{i}]" for i,duration in enumerate(durations)]+["[v0][v1][v2]concat=n=3:v=1:a=0,format=yuv420p[v]"])
        cmd+=["-filter_complex_threads","1","-filter_complex",f,"-map","[v]","-map","3:a:0","-t",str(total),"-c:v","libx264","-preset","fast","-crf","19","-r","30","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-movflags","+faststart","-threads","2",str(path)]
        from .video_provider_pool import route
        result=route(images,durations,audio,None,30,path,
                     lambda: subprocess.run(cmd,check=True,timeout=180))
    return {**validate(path),"video_provider":result["provider"],
            "provider_attempts":result["attempts"],"provider_checks":result["checks"]}
def produce(root:Path):
    root.mkdir(parents=True,exist_ok=True)
    con=sqlite3.connect(root/"state.sqlite")
    con.execute("CREATE TABLE IF NOT EXISTS jobs(uid TEXT PRIMARY KEY,media_hash TEXT UNIQUE,status TEXT NOT NULL)")
    try:
        # Stable daily rotation across fresh GitHub runners; catalog repeats after its length.
        day_index = int(os.environ.get("DEALRADAR_DAY_INDEX", __import__("datetime").datetime.now(__import__("datetime").timezone.utc).strftime("%Y%m%d")))
        items = CATALOG[day_index % len(CATALOG):] + CATALOG[:day_index % len(CATALOG)]
        for item in items:
            uid=hashlib.sha256("|".join(item).encode()).hexdigest()[:24]
            if con.execute("SELECT 1 FROM jobs WHERE uid=?",(uid,)).fetchone():continue
            con.execute("INSERT INTO jobs(uid,status) VALUES(?,'RENDERING')",(uid,));con.commit()
            output=root/(uid+".mp4")
            qa=render(item,output)
            if con.execute("SELECT 1 FROM jobs WHERE media_hash=?",(qa["sha256"],)).fetchone():raise ValueError("Duplicate media detected")
            con.execute("UPDATE jobs SET status='VALIDATED',media_hash=? WHERE uid=?",(qa["sha256"],uid));con.commit()
            return {"id":uid,"language":item[0],"title":item[3],"file":str(output),"qa":qa,"status":"VALIDATED_NOT_PUBLISHED"}
        return {"status":"NO_NEW_BRIEFS"}
    finally:con.close()
if __name__=="__main__":
    print(json.dumps(produce(Path(os.environ.get("OUTPUT_DIR","./output"))),ensure_ascii=False))
