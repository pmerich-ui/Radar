"""Stage only verified final public media; never call a publisher here."""
import argparse
from datetime import datetime, timezone, timedelta
import hashlib
import json
import re
from pathlib import Path
import subprocess
from .video_qa_agent import inspect
from .buffer_delivery import image_qa
from .buffer_worker import TARGET, TARGET_CHANNELS, delivery_marker, delivery_claims, git

FLAGS = ("rights_verified", "facts_verified", "publication_authorized")
AFFILIATE_FLAGS = ("price_verified", "delivery_verified", "affiliate_verified", "disclosure_verified")

def expired_reservation(root, key):
    """Only a matching expired ready receipt without any delivery attempt is reusable."""
    root = Path(root)
    try:
        slot = json.loads((root / "ready/receipt.json").read_text())
        lock = json.loads((root / "content-locks" / (key + ".json")).read_text())
        digest = slot["sha256"]
        if not re.fullmatch("[a-f0-9]{64}", digest):
            return False
        return (slot["content_key"] == lock["content_key"] == key and lock["sha256"] == digest
                and not any((root / "delivery-locks").glob(digest + "*.json"))
                and datetime.fromisoformat(slot["expires_at"]) <= datetime.now(timezone.utc))
    except (ValueError, KeyError, TypeError, OSError):
        return False


def stage(video, receipt, checkout, qa=inspect, git_call=git):
    root = Path(checkout).resolve()
    video = Path(video)
    evidence = json.loads(Path(receipt).read_text(encoding="utf-8"))
    data = video.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    ext = video.suffix.lower()
    if ext not in (".mp4", ".png", ".jpg", ".jpeg") or not 0 < len(data) <= 100*1024*1024:
        raise ValueError("INVALID_MEDIA")
    ready_name = "video.mp4" if ext == ".mp4" else "image" + ext
    if evidence.get("sha256") != digest or evidence.get("channel_handle") not in TARGET_CHANNELS:
        raise ValueError("MEDIA_HASH_MISMATCH")
    if any(evidence.get(k) is not True for k in FLAGS) or type(evidence.get("affiliate_ad")) is not bool:
        raise ValueError("PUBLICATION_EVIDENCE_REQUIRED")
    if evidence["affiliate_ad"] and any(evidence.get(k) is not True for k in AFFILIATE_FLAGS):
        raise ValueError("AFFILIATE_EVIDENCE_REQUIRED")
    if not isinstance(evidence.get("caption"), str) or not evidence["caption"].strip():
        raise ValueError("CAPTION_REQUIRED")
    approved = datetime.fromisoformat(evidence["approved_at"].replace("Z","+00:00"))
    if approved.tzinfo is None or not timedelta(0) <= datetime.now(timezone.utc)-approved <= timedelta(hours=24):
        raise ValueError("STALE_APPROVAL")
    if ext == ".mp4":
        if qa(video).get("status") != "TECHNICAL_PASS":
            raise ValueError("TECHNICAL_QA_REQUIRED")
    elif not image_qa(video):
        raise ValueError("IMAGE_TECHNICAL_QA_REQUIRED")
    if git_call(root,"branch","--show-current").stdout.strip() != "dealradar-media":
        raise ValueError("WRONG_MEDIA_BRANCH")
    if git_call(root,"status","--porcelain").stdout.strip():
        raise ValueError("DIRTY_MEDIA_CHECKOUT")
    ready = root/"ready"
    if not ready.resolve().is_relative_to(root):
        raise ValueError("INVALID_ASSET_PATH")
    if delivery_claims(root, digest):
        return "DUPLICATE_PREVENTED"
    content_key = evidence.get("content_key")
    if content_key is not None and (not isinstance(content_key, str) or
                                    re.fullmatch(r"[a-f0-9]{64}", content_key) is None):
        raise ValueError("INVALID_CONTENT_KEY")
    content_marker = root / "content-locks" / (content_key + ".json") if content_key else None
    if content_marker is not None:
        if not content_marker.resolve().is_relative_to(root):
            raise ValueError("INVALID_CONTENT_LOCK_PATH")
        if content_marker.exists() and not expired_reservation(root, content_key):
            return "DUPLICATE_PREVENTED"
    slot_names = ("video.mp4", "image.png", "image.jpg", "image.jpeg")
    current_assets = [ready / name for name in slot_names if (ready / name).exists()]
    old_asset = None
    if (ready / "receipt.json").exists() or current_assets:
        if not (ready / "receipt.json").is_file() or len(current_assets) != 1:
            raise ValueError("INCOMPLETE_READY_SLOT")
        old_asset = current_assets[0]
        if old_asset.is_symlink():
            raise ValueError("INVALID_ASSET_PATH")
        previous = json.loads((ready / "receipt.json").read_text())
        old = hashlib.sha256(old_asset.read_bytes()).hexdigest()
        if previous.get("sha256") != old:
            raise ValueError("INVALID_READY_SLOT")
        renewal = bool(content_key and expired_reservation(root, content_key))
        if old == digest and not renewal:
            return "ALREADY_STAGED" if previous.get("channel_handle", TARGET) == evidence.get("channel_handle") else "DUPLICATE_PREVENTED"
        marker = delivery_marker(root, old, previous.get("channel_handle", TARGET))
        if any(p != marker for p in delivery_claims(root, old)):
            raise ValueError("READY_SLOT_OCCUPIED")
        if marker.exists():
            # Never replace an uncertain or in-flight provider mutation.
            if not marker.is_file() or json.loads(marker.read_text()).get("status") != "SCHEDULED":
                raise ValueError("READY_SLOT_OCCUPIED")
        else:
            # An expired, never-claimed asset cannot be delivered by the worker.
            # Allow fresh verified media to replace it without touching any locks.
            try:
                previous_at = datetime.fromisoformat(previous["approved_at"].replace("Z", "+00:00"))
            except (KeyError, ValueError, TypeError, AttributeError):
                raise ValueError("READY_SLOT_OCCUPIED") from None
            if not renewal and (previous_at.tzinfo is None or datetime.now(timezone.utc) - previous_at <= timedelta(hours=24)):
                raise ValueError("READY_SLOT_OCCUPIED")
    public = {k:evidence[k] for k in ("sha256","channel_handle","approved_at","caption","affiliate_ad",*FLAGS,*AFFILIATE_FLAGS,"content_key","offer_id","price_chf","expires_at","link_sha256") if k in evidence}
    if evidence.get("image_rights_source") == "authenticated_awin_datafeed":
        from .awin_image_rights import POLICY
        photo_hash = evidence.get("product_photo_sha256")
        if not isinstance(photo_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", photo_hash) or evidence.get("image_rights_policy") != POLICY:
            raise ValueError("INVALID_AWIN_IMAGE_RIGHTS_PROOF")
        public.update(image_rights_source="authenticated_awin_datafeed", image_rights_policy=POLICY, product_photo_sha256=photo_hash)
    ready.mkdir(exist_ok=True)
    for name in (*slot_names, "receipt.json"):
        if (ready / name).is_symlink():
            raise ValueError("INVALID_ASSET_PATH")
    if old_asset is not None and old_asset.name != ready_name:
        old_asset.unlink()
    (ready / ready_name).write_bytes(data)
    (ready / "receipt.json").write_text(json.dumps(public,ensure_ascii=False)+"\n",encoding="utf-8")
    if content_marker is not None:
        content_marker.parent.mkdir(parents=True, exist_ok=True)
        lock = {"sha256": digest, "content_key": content_key}
        if evidence.get("affiliate_ad") is True and isinstance(evidence.get("offer_id"), str) and re.fullmatch(r"[a-f0-9]{24}", evidence["offer_id"]):
            lock["offer_id"] = evidence["offer_id"]
        content_marker.write_text(json.dumps(lock)+"\n", encoding="utf-8")
        git_call(root,"add","-A","--","ready",str(content_marker.relative_to(root)))
    else:
        git_call(root,"add","-A","--","ready")
    git_call(root,"-c","user.name=DealRadar production","-c","user.email=41898282+github-actions[bot]@users.noreply.github.com","commit","-m","Stage verified media "+digest[:12])
    git_call(root,"push","origin","HEAD:refs/heads/dealradar-media")
    return "STAGED"


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("video")
    p.add_argument("verified_receipt")
    p.add_argument("media_checkout")
    a=p.parse_args()
    try:
        print(json.dumps({"status":stage(a.video,a.verified_receipt,a.media_checkout)}))
    except Exception as exc:
        print(json.dumps({"status":"BLOCKED","error_type":type(exc).__name__}))
        raise SystemExit(2)
