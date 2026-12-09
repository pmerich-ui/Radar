"""Direct Buffer media upload and scheduling for independently approved media.

Requires a securely configured BUFFER_API_KEY and private persistent state.
Never retries an uncertain publish mutation. No credentials in logs or receipts.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from urllib.request import Request, build_opener, HTTPSHandler, HTTPRedirectHandler

from .video_qa_agent import inspect

ORG = os.getenv("BUFFER_ORGANIZATION_ID", "")
CHANNEL = os.getenv("BUFFER_CHANNEL_ID", "")
MAX_BYTES = 100 * 1024 * 1024


class ProviderCooldown(ValueError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(url, token, body, headers):
    if url not in {"https://uploads.buffer.com/uploads", "https://api.buffer.com"}:
        raise ValueError("INVALID_ENDPOINT")
    req = Request(url, data=body, method="POST", headers={"Authorization":"Bearer "+token, **headers})
    with build_opener(HTTPSHandler(), NoRedirect()).open(req, timeout=90) as response:
        return json.loads(response.read(2 * 1024 * 1024))


def media_kind(path):
    return {".mp4": ("video", "video/mp4"), ".png": ("image", "image/png"), ".jpg": ("image", "image/jpeg"), ".jpeg": ("image", "image/jpeg")}[Path(path).suffix.lower()]


def image_qa(path):
    from PIL import Image, ImageStat
    try:
        with Image.open(path) as im:
            im.verify()
        with Image.open(path) as im:
            expected = "PNG" if Path(path).suffix.lower() == ".png" else "JPEG"
            if im.format != expected or im.size != (1080, 1920):
                return False
            return max(ImageStat.Stat(im.convert("RGB")).stddev) > 2
    except Exception:
        return False


def upload(video, token, call=request):
    path = Path(video)
    data = path.read_bytes()
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError("UNSUPPORTED_UPLOAD_SIZE")
    b64 = lambda value: base64.b64encode(value.encode()).decode()
    result = call("https://uploads.buffer.com/uploads", token, data, {
        "Tus-Resumable":"1.0.0", "Content-Type":"application/offset+octet-stream",
        "Upload-Length":str(len(data)), "Upload-Metadata":"filename "+b64(path.name)+",organizationId "+b64(ORG)})
    kind, mime = media_kind(path)
    if result.get("status") != "ready" or result.get("type") != kind or result.get("mimeType") != mime or not result.get("id"):
        raise ValueError("BUFFER_ASSET_NOT_READY")
    return str(result["id"])


def schedule(asset_id, caption, token, call=request, kind="video"):
    if kind not in ("image", "video"):
        raise ValueError("INVALID_MEDIA_KIND")
    # JSON string encoding is valid for GraphQL string literals. Enums and
    # target channel are fixed; never interpolate arbitrary GraphQL syntax.
    query = ('mutation { createPost(input: {text: '+json.dumps(caption, ensure_ascii=True)+
             ', channelId: '+json.dumps(CHANNEL)+', schedulingType: automatic, mode: shareNow, assets: [{'+kind+': {id: '+
             json.dumps(asset_id)+'}}]}) { ... on PostActionSuccess { post { id dueAt } } ... on MutationError { message } } }')
    result = call("https://api.buffer.com", token, json.dumps({"query":query}).encode(), {"Content-Type":"application/json"})
    post = (result.get("data") or {}).get("createPost") or {}
    message = str(post.get("message", "")).lower()
    if ("24 hours" in message or "rate limit" in message or "large number of posts" in message):
        raise ProviderCooldown("PROVIDER_COOLDOWN")
    post = post.get("post") or {}
    if not post.get("id"):
        raise ValueError("BUFFER_POST_NOT_CONFIRMED")
    return {"id":str(post["id"]), "dueAt":post.get("dueAt")}


def deliver(video, receipt, db_path, token=None, qa=inspect, call=request):
    token = token or os.getenv("BUFFER_API_KEY", "")
    if not token:
        raise ValueError("BUFFER_API_KEY_NOT_CONFIGURED")
    if not ORG or not CHANNEL:
        raise ValueError("BUFFER_DESTINATION_NOT_CONFIGURED")
    p = Path(video)
    if not p.is_file() or p.suffix.lower() not in (".mp4", ".png", ".jpg", ".jpeg") or not 0 < p.stat().st_size <= MAX_BYTES:
        raise ValueError("INVALID_MEDIA")
    digest = hashlib.sha256(p.read_bytes()).hexdigest()
    evidence = json.loads(Path(receipt).read_text(encoding="utf-8"))
    flags = ("rights_verified", "facts_verified", "publication_authorized")
    if (evidence.get("sha256") != digest or evidence.get("channel_id") != CHANNEL or
            any(evidence.get(k) is not True for k in flags) or type(evidence.get("affiliate_ad")) is not bool or not isinstance(evidence.get("caption"), str) or not evidence["caption"].strip()):
        raise ValueError("PUBLICATION_EVIDENCE_REQUIRED")
    if evidence.get("affiliate_ad") is True and any(evidence.get(k) is not True for k in ("price_verified","delivery_verified","affiliate_verified","disclosure_verified")):
        raise ValueError("AFFILIATE_EVIDENCE_REQUIRED")
    kind, _ = media_kind(p)
    if not (image_qa(p) if kind == "image" else qa(p).get("status") == "TECHNICAL_PASS"):
        raise ValueError("TECHNICAL_QA_REQUIRED")
    db = sqlite3.connect(db_path, timeout=10)
    try:
        db.execute("CREATE TABLE IF NOT EXISTS buffer_delivery (sha256 TEXT PRIMARY KEY,status TEXT NOT NULL,asset_id TEXT,post_id TEXT,due_at TEXT)")
        db.commit()
        with db:
            created = db.execute("INSERT OR IGNORE INTO buffer_delivery VALUES (?,'UPLOAD_STARTED',NULL,NULL,NULL)", (digest,)).rowcount
        if not created:
            status, asset, post, due = db.execute("SELECT status,asset_id,post_id,due_at FROM buffer_delivery WHERE sha256=?", (digest,)).fetchone()
            return {"status":status,"asset_id":asset,"post_id":post,"due_at":due,"duplicate_prevented":True}
        asset = upload(p, token, call)
        with db:
            db.execute("UPDATE buffer_delivery SET status='ASSET_READY',asset_id=? WHERE sha256=?",(asset,digest))
        # Persist the uncertain state before mutation. A lost reply must be
        # reconciled against Buffer, never automatically retried.
        with db:
            db.execute("UPDATE buffer_delivery SET status='POST_REQUESTED' WHERE sha256=?",(digest,))
        post = schedule(asset, evidence["caption"], token, call, kind=kind)
        with db:
            db.execute("UPDATE buffer_delivery SET status='SCHEDULED',post_id=?,due_at=? WHERE sha256=?",(post["id"],post["dueAt"],digest))
        return {"status":"SCHEDULED","asset_id":asset,"post_id":post["id"],"due_at":post["dueAt"],"published":False}
    finally:
        db.close()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("video")
    parser.add_argument("receipt")
    parser.add_argument("private_db")
    args = parser.parse_args()
    try:
        print(json.dumps(deliver(args.video,args.receipt,args.private_db)))
    except Exception as exc:
        # Never print URLs, headers or provider response bodies.
        reason = str(exc) if type(exc) is ValueError and str(exc).isupper() and str(exc).replace("_", "").isalnum() else "PROVIDER_OR_IO_ERROR"
        print(json.dumps({"status":"BLOCKED","error_type":type(exc).__name__,"reason":reason}))
        raise SystemExit(2)
