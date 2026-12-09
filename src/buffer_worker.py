"""Run the approved delivery job from a dedicated media checkout.

The public branch may contain ONLY final, independently approved public media,
public caption and non-sensitive hash/status receipts. No private evidence,
credentials, source feeds or unapproved drafts. A durable Git claim is committed
before contacting Buffer, so a fresh runner cannot repeat an uncertain post.
"""
from datetime import datetime, timezone, timedelta
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from . import buffer_delivery
from .buffer_delivery import deliver

TARGET = "dy3ko4nveu0o"


def configure_destination():
    """Resolve the exact public TikTok handle using the authorized account."""
    from .buffer_api import call, CHANNELS_QUERY
    orgs = call(CHANNELS_QUERY).get("account", {}).get("organizations", [])
    matches = []
    for org in orgs:
        query = "query { channels(input: { organizationId: %s }) { id name service isQueuePaused } }" % json.dumps(org["id"])
        channels = call(query).get("channels", [])
        for c in channels:
            if str(c.get("service", "")).lower()=="tiktok" and TARGET in {str(c.get("name", "")).lstrip("@"),str(c.get("displayName", "")).lstrip("@")} and c.get("isQueuePaused") is not True:
                matches.append((org["id"],c["id"]))
    if len(matches)!=1:
        raise ValueError("EXACT_TARGET_CHANNEL_UNAVAILABLE")
    buffer_delivery.ORG,buffer_delivery.CHANNEL=matches[0]


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True,
                          capture_output=True, text=True, timeout=60)


def persist(root, marker, status, digest, delivery=None):
    marker.parent.mkdir(parents=True, exist_ok=True)
    record = {"sha256":digest,"status":status}
    if delivery and status == "SCHEDULED":
        for key in ("post_id", "asset_id", "due_at"):
            if isinstance(delivery.get(key), str):
                record[key] = delivery[key]
    marker.write_text(json.dumps(record,indent=2)+"\n",encoding="utf-8")
    git(root,"add","--",str(marker.relative_to(root)))
    git(root,"-c","user.name=DealRadar delivery","-c","user.email=41898282+github-actions[bot]@users.noreply.github.com",
        "commit","-m",f"Delivery {status}: {digest[:12]}")
    git(root,"push","origin","HEAD:refs/heads/dealradar-media")


def run(root):
    root = Path(root).resolve()
    video, receipt = root/"ready/video.mp4",root/"ready/receipt.json"
    if not video.is_file() or not receipt.is_file():
        return "NO_APPROVED_MEDIA"
    if not os.getenv("BUFFER_API_KEY"):
        return "BUFFER_CONFIGURATION_MISSING"
    if not video.resolve().is_relative_to(root) or not receipt.resolve().is_relative_to(root):
        return "INVALID_ASSET_PATH"
    digest = hashlib.sha256(video.read_bytes()).hexdigest()
    evidence = json.loads(receipt.read_text(encoding="utf-8"))
    if evidence.get("sha256") != digest or evidence.get("channel_handle") != TARGET:
        return "MEDIA_HASH_MISMATCH"
    try:
        approved = datetime.fromisoformat(evidence.get("approved_at", "").replace("Z", "+00:00"))
        if approved.tzinfo is None or not timedelta(0) <= datetime.now(timezone.utc)-approved <= timedelta(hours=24):
            return "STALE_APPROVAL"
    except (ValueError,TypeError):
        return "APPROVAL_TIMESTAMP_REQUIRED"
    marker = root/"delivery-locks"/(digest+".json")
    if marker.exists():
        return "EXISTING_DELIVERY_LOCK_RECONCILE_ONLY"
    cooldown = root/"state/tiktok-cooldown.json"
    if cooldown.exists():
        try:
            until = datetime.fromisoformat(json.loads(cooldown.read_text())["until"])
            if until.tzinfo is None:
                return "COOLDOWN_STATE_INVALID"
            if datetime.now(timezone.utc) < until:
                return "TIKTOK_PROVIDER_COOLDOWN"
        except (ValueError, KeyError, TypeError, OSError):
            return "COOLDOWN_STATE_INVALID"
    configure_destination()
    # Non-force push is the durable lock. Concurrent workers must not call
    # Buffer if the remote branch moved or a previous attempt already exists.
    persist(root,marker,"CLAIMED",digest)
    result = None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            private_receipt=Path(tmp)/"receipt.json"
            evidence["channel_id"]=buffer_delivery.CHANNEL
            private_receipt.write_text(json.dumps(evidence),encoding="utf-8")
            result = deliver(video,private_receipt,Path(tmp)/"state.sqlite")
        status = "SCHEDULED" if result.get("status") == "SCHEDULED" else "RECONCILIATION_REQUIRED"
    except buffer_delivery.ProviderCooldown:
        cooldown.parent.mkdir(parents=True, exist_ok=True)
        cooldown.write_text(json.dumps({"until": (datetime.now(timezone.utc)+timedelta(hours=24)).isoformat()}))
        git(root,"add","--",str(cooldown.relative_to(root)))
        status = "RECONCILIATION_REQUIRED"
    except Exception:
        status = "RECONCILIATION_REQUIRED"
    persist(root,marker,status,digest,result)
    return status


if __name__ == "__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("media_checkout")
    args=p.parse_args()
    try:
        print(json.dumps({"status":run(args.media_checkout)}))
    except Exception as exc:
        print(json.dumps({"status":"BLOCKED","error_type":type(exc).__name__}))
        raise SystemExit(2)
