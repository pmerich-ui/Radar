"""One product-specific purchase path for an organic DealRadar image and its caption."""
import hashlib
from urllib.parse import urlencode, urlsplit, parse_qs
from .awin_clickref_attribution import tagged_link

BASE = "https://pmerich-ui.github.io/Radar/"

def purchase_path(brief, channel):
    offer = hashlib.sha256((str(brief["merchant_id"])+":"+str(brief["aw_product_id"])).encode()).hexdigest()[:24]
    # Validate the exact publisher/merchant link before making a public route.
    affiliate = tagged_link(brief["affiliate_url"], offer, channel)
    parsed = urlsplit(affiliate)
    q = parse_qs(parsed.query)
    if parsed.path == "/pclick.php":
        matches = q.get("m") == [str(brief["merchant_id"])] and q.get("p") == [str(brief["aw_product_id"])]
    else:
        matches = q.get("awinmid") == [str(brief["merchant_id"])] and q.get("ued") == [brief.get("product_url")]
    if not matches:
        raise ValueError("PURCHASE_PRODUCT_MISMATCH")
    url = BASE + "?" + urlencode({"src":channel,"offer":offer}) + "#angebote"
    return {"offer_id":offer,"url":url,"affiliate":affiliate,"code":offer[:8].upper()}

def draw_purchase_qr(canvas, url, x, y, max_side=300):
    """Black/white QR, four-module quiet zone, integer pixels, never resampled."""
    from PIL import Image, ImageDraw
    from reportlab.graphics.barcode.qr import QrCodeWidget
    if not isinstance(url,str) or not url.startswith(BASE+"?") or len(url)>180:
        raise ValueError("INVALID_PURCHASE_ROUTE")
    widget=QrCodeWidget(url,barLevel="M")
    widget.qr.make()
    count=widget.qr.getModuleCount()
    scale=max_side//(count+8)
    if scale<4:
        raise ValueError("QR_TOO_SMALL")
    size=(count+8)*scale
    image=Image.new("RGB",(size,size),"white")
    draw=ImageDraw.Draw(image)
    for row,line in enumerate(widget.qr.modules):
        for col,active in enumerate(line):
            if active:
                a,b=(col+4)*scale,(row+4)*scale
                draw.rectangle((a,b,a+scale-1,b+scale-1),fill="black")
    canvas.paste(image,(x,y))
    return size
