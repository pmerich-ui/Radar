"""Synthetic renderer test only; never a publishable offer."""
import tempfile,json,hashlib,math,wave,struct
from pathlib import Path
from datetime import datetime,timezone
from PIL import Image,ImageDraw
from .product_campaign import produce

def main():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        photo=root/"test.png"
        im=Image.new("RGBA",(800,800))
        ImageDraw.Draw(im).rounded_rectangle((160,200,640,600),radius=70,fill="#7799aa")
        im.save(photo)
        audio=root/"original.wav"
        with wave.open(str(audio),"wb") as w:
            w.setparams((1,2,24000,0,"NONE","not compressed"))
            w.writeframes(b"".join(struct.pack("<h",int(2200*math.sin(2*math.pi*220*i/24000)*(0.6+0.4*math.sin(2*math.pi*2*i/24000)))) for i in range(24000*4)))
        digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
        b=dict(title="TECHNISCHER TEST - NICHT VERÖFFENTLICHEN",merchant="Test",product_url="https://example.invalid/test",affiliate_url="https://www.awin1.com/test",checked_at=datetime.now(timezone.utc).isoformat(),price_evidence="synthetic test only",delivery_evidence="synthetic test only",rights_evidence="original synthetic geometry",affiliate_evidence="synthetic test only",photo=photo.name,photo_sha256=digest(photo),audio=audio.name,audio_sha256=digest(audio),audio_rights_evidence="original generated sine wave",currency="CHF",swiss_delivery=True,price="1.00")
        manifest=root/"test.json"
        manifest.write_text(json.dumps(b))
        result=produce(manifest,root/"out")
        assert result["publishable"] is False
        assert result.get("video") and result.get("image")
        print("CAMPAIGN_SMOKE="+json.dumps({"image":True,"video":True,"qa":result["technical_qa"]["status"],"publishable":False}))
        assert result["technical_qa"]["status"]=="TECHNICAL_PASS"
if __name__=="__main__":main()
