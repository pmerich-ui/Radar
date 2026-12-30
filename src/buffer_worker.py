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
import re
from pathlib import Path
from zoneinfo import ZoneInfo
import subprocess
import tempfile
from . import buffer_delivery
from .buffer_delivery import deliver

TARGET = "dy3ko4nveu0o"  # Legacy guides and locks retain their destination.
PRIMARY_TARGET = "erco227"
TARGET_CHANNELS = {
    TARGET: ("6aeccbd04fd516ebbbb34ca0", "6b165be45ead0a865d40cec8"),
    PRIMARY_TARGET: ("6aeccbd04fd516ebbbb34ca0", "6aeccdabe29c69a17173a06c"),
}

def delivery_marker(root, digest, target=TARGET):
    if target not in TARGET_CHANNELS or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise ValueError("INVALID_DELIVERY_TARGET")
    return Path(root) / "delivery-locks" / (digest + (".erco227" if target == PRIMARY_TARGET else "") + ".json")

def delivery_claims(root, digest):
    # Global SHA deduplication: identical original media cannot go to a second account.
    return [p for target in TARGET_CHANNELS if (p := delivery_marker(root, digest, target)).exists()]

KNOWN_COOLDOWN_UNTIL = datetime(2026, 12, 10, 14, 30, tzinfo=timezone.utc)

# Conservative zero-additional-cost and anti-spam guard. Publication remains
# subject to stricter TikTok or Buffer provider limits and cooldown responses.
MAX_CLAIMS_ROLLING_24H = 5
CHANNEL_CONFIG = Path(__file__).resolve().parents[1] / "config/tiktok_channels.json"
PUBLISH_SLOT_TOLERANCE_MINUTES = 30


def publication_slot_id(target, now=None):
    """Return the configured Swiss local slot ID, or None outside a slot."""
    if target not in TARGET_CHANNELS:
        return None
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        return None
    try:
        config = json.loads(CHANNEL_CONFIG.read_text(encoding="utf-8"))
        schedule = config["schedule"]
        zone = ZoneInfo(schedule["timezone"])
        if schedule["timezone"] != "Europe/Zurich":
            return None
        channel = next(x for x in schedule["channels"] if x.get("handle") == target)
        slots = channel["local_times"]
        local = now.astimezone(zone)
        minute = local.hour * 60 + local.minute
        for value in slots:
            hour_text, minute_text = value.split(":", 1)
            hour, minute_part = int(hour_text), int(minute_text)
            if not (0 <= hour <= 23 and 0 <= minute_part <= 59):
                return None
            if abs(minute - (hour * 60 + minute_part)) <= PUBLISH_SLOT_TOLERANCE_MINUTES:
                return f"{target}:{local.date().isoformat()}:{value}"
    except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration):
        return None
    return None


def active_claims(root, now=None):
    """Read a persistent rolling 24h budget; invalid state blocks publishing."""
    now = now or datetime.now(timezone.utc)
    path = Path(root) / "state/buffer-publication-budget.json"
    if not path.exists():
        return []
    if not path.is_file() or path.stat().st_size > 100000:
        raise ValueError("INVALID_PUBLICATION_BUDGET")
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or doc.get("version") != 1 or not isinstance(doc.get("claims"), list):
        raise ValueError("INVALID_PUBLICATION_BUDGET")
    valid, seen = [], set()
    for entry in doc["claims"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("sha256"), str) or not re.fullmatch(r"[a-f0-9]{64}", entry["sha256"]):
            raise ValueError("INVALID_PUBLICATION_CLAIM")
        timestamp = datetime.fromisoformat(str(entry.get("at", "")).replace("Z", "+00:00"))
        if timestamp.tzinfo is None or timestamp > now + timedelta(minutes=1):
            raise ValueError("INVALID_PUBLICATION_CLAIM_TIME")
        if now - timestamp < timedelta(hours=24):
            if entry["sha256"] in seen:
                raise ValueError("DUPLICATE_PUBLICATION_CLAIM")
            seen.add(entry["sha256"])
            claim = {"sha256": entry["sha256"], "at": timestamp.isoformat()}
            handle = entry.get("channel_handle")
            slot_id = entry.get("slot_id")
            if handle is not None:
                if handle not in TARGET_CHANNELS:
                    raise ValueError("INVALID_PUBLICATION_CHANNEL")
                claim["channel_handle"] = handle
            if slot_id is not None:
                if handle not in TARGET_CHANNELS or not isinstance(slot_id, str) or not slot_id.startswith(handle + ":"):
                    raise ValueError("INVALID_PUBLICATION_SLOT")
                claim["slot_id"] = slot_id
            valid.append(claim)
    if len(valid) > MAX_CLAIMS_ROLLING_24H:
        raise ValueError("PUBLICATION_BUDGET_EXCEEDED")
    return valid


def reconcile_cooldown(root, *, cooldown_file='state/tiktok-cooldown.json', known_cooldown=None):
    """Read provider errors before any new publish; fail closed on read failure."""
    from .buffer_api import call
    query = """query { posts(input: {organizationId: %s, filter: {channelIds: [%s], status: [error]}}, first: 100) { edges { node { id status dueAt createdAt error { message } } } pageInfo { hasNextPage } } }""" % (json.dumps(buffer_delivery.ORG), json.dumps(buffer_delivery.CHANNEL))
    data = call(query).get("posts")
    if not isinstance(data, dict) or not isinstance(data.get("edges"), list) or data.get("pageInfo", {}).get("hasNextPage") is not False:
        raise ValueError("PROVIDER_HISTORY_INCOMPLETE")
    until = KNOWN_COOLDOWN_UNTIL if known_cooldown is None else known_cooldown
    now = datetime.now(timezone.utc)
    for edge in data["edges"]:
        post = edge["node"]
        message = str((post.get("error") or {}).get("message", "")).lower()
        if "24 hours" in message or "rate limit" in message or "large number of posts" in message:
            stamp = datetime.fromisoformat((post.get("dueAt") or post["createdAt"]).replace("Z", "+00:00"))
            until = max(until, stamp + timedelta(hours=24, minutes=1))
    if until > now:
        path = root / cooldown_file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"until": until.isoformat()}))
        git(root,"add","--",str(path.relative_to(root)))
        if git(root,"diff","--cached","--name-only").stdout.strip():
            git(root,"-c","user.name=DealRadar delivery","-c","user.email=41898282+github-actions[bot]@users.noreply.github.com","commit","-m","Persist TikTok provider cooldown")
            git(root,"push","origin","HEAD:refs/heads/dealradar-media")
        return True
    return False


def configure_destination(target=TARGET):
    """Resolve the exact public TikTok handle using the authorized account."""
    if target not in TARGET_CHANNELS:
        raise ValueError("EXACT_TARGET_CHANNEL_UNAVAILABLE")
    from .buffer_api import call, CHANNELS_QUERY
    orgs = call(CHANNELS_QUERY).get("account", {}).get("organizations", [])
    matches = []
    for org in orgs:
        query = "query { channels(input: { organizationId: %s }) { id name service isQueuePaused } }" % json.dumps(org["id"])
        channels = call(query).get("channels", [])
        for c in channels:
            if str(c.get("service", "")).lower()=="tiktok" and target in {str(c.get("name", "")).lstrip("@"),str(c.get("displayName", "")).lstrip("@")} and c.get("isQueuePaused") is not True:
                matches.append((org["id"],c["id"]))
    if matches != [TARGET_CHANNELS[target]]:
        raise ValueError("EXACT_TARGET_CHANNEL_UNAVAILABLE")
    buffer_delivery.ORG,buffer_delivery.CHANNEL=matches[0]


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True,
                          capture_output=True, text=True, timeout=60)


def persist(root, marker, status, digest, delivery=None, *, target=None, slot_id=None):
    marker.parent.mkdir(parents=True, exist_ok=True)
    budget_path = root / "state/buffer-publication-budget.json"
    if status == "CLAIMED":
        active = active_claims(root)
        if len(active) >= MAX_CLAIMS_ROLLING_24H:
            raise ValueError("PUBLICATION_BUDGET_EXCEEDED")
        if not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError("INVALID_PUBLICATION_HASH")
        claim = {"sha256": digest, "at": datetime.now(timezone.utc).isoformat()}
        if target is not None:
            if target not in TARGET_CHANNELS:
                raise ValueError("INVALID_PUBLICATION_CHANNEL")
            claim["channel_handle"] = target
        if slot_id is not None:
            if target not in TARGET_CHANNELS or not isinstance(slot_id, str) or not slot_id.startswith(target + ":"):
                raise ValueError("INVALID_PUBLICATION_SLOT")
            claim["slot_id"] = slot_id
        active.append(claim)
        budget_path.parent.mkdir(parents=True, exist_ok=True)
        if not budget_path.resolve().is_relative_to(root):
            raise ValueError("INVALID_BUDGET_PATH")
        budget_path.write_text(json.dumps({"version": 1, "claims": active})+"\n", encoding="utf-8")
    record = {"sha256":digest,"status":status}
    if delivery and status == "SCHEDULED":
        for key in ("post_id", "asset_id", "due_at"):
            if isinstance(delivery.get(key), str):
                record[key] = delivery[key]
    marker.write_text(json.dumps(record,indent=2)+"\n",encoding="utf-8")
    if status == "CLAIMED":
        git(root,"add","--",str(marker.relative_to(root)),str(budget_path.relative_to(root)))
    else:
        git(root,"add","--",str(marker.relative_to(root)))
    git(root,"-c","user.name=DealRadar delivery","-c","user.email=41898282+github-actions[bot]@users.noreply.github.com",
        "commit","-m",f"Delivery {status}: {digest[:12]}")
    git(root,"push","origin","HEAD:refs/heads/dealradar-media")


def current_offer(receipt, catalog=None, now=None):
    """Require a fresh matching public record for the exact advertised product."""
    now = now or datetime.now(timezone.utc)
    try:
        if catalog is None:
            if os.getenv("GITHUB_ACTIONS") == "true" and not (Path(os.environ["RUNNER_TEMP"]) / "catalog-synced.flag").is_file():
                return False
            catalog = json.loads(Path("docs/offers.json").read_text())
        matches = [o for o in catalog if o["id"] == receipt["offer_id"]]
        if len(matches) != 1:
            return False
        offer = matches[0]
        return (offer["currency"] == "CHF" and offer["available"] is True
                and offer["price"] == receipt["price_chf"] > 0
                and hashlib.sha256(offer["affiliate_url"].encode()).hexdigest() == receipt["link_sha256"]
                and datetime.fromisoformat(offer["checked_at"]) <= now
                < min(datetime.fromisoformat(offer["expires_at"]), datetime.fromisoformat(receipt["expires_at"])))
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        return False


def run(root):
    root = Path(root).resolve()
    receipt = root/"ready/receipt.json"
    candidates = [root/"ready"/name for name in ("video.mp4", "image.png", "image.jpg", "image.jpeg") if (root/"ready"/name).is_file()]
    if not candidates or not receipt.is_file():
        return "NO_APPROVED_MEDIA"
    if len(candidates) != 1:
        return "AMBIGUOUS_READY_MEDIA"
    video = candidates[0]
    if not os.getenv("BUFFER_API_KEY"):
        return "BUFFER_CONFIGURATION_MISSING"
    if not video.resolve().is_relative_to(root) or not receipt.resolve().is_relative_to(root):
        return "INVALID_ASSET_PATH"
    digest = hashlib.sha256(video.read_bytes()).hexdigest()
    evidence = json.loads(receipt.read_text(encoding="utf-8"))
    target = evidence.get("channel_handle")
    if evidence.get("sha256") != digest or target not in TARGET_CHANNELS:
        return "MEDIA_HASH_MISMATCH"
    marker = delivery_marker(root, digest, target)
    if any(p != marker for p in delivery_claims(root, digest)):
        return "EXISTING_DELIVERY_LOCK_RECONCILE_ONLY"
    if marker.exists():
        if json.loads(marker.read_text()).get("status") != "SCHEDULED":
            return "RECONCILIATION_REQUIRED"
        return "EXISTING_DELIVERY_LOCK_RECONCILE_ONLY"
    if evidence.get("affiliate_ad") and not current_offer(evidence):
        return "OFFER_RECHECK_REQUIRED"
    try:
        approved = datetime.fromisoformat(evidence.get("approved_at", "").replace("Z", "+00:00"))
        if approved.tzinfo is None or not timedelta(0) <= datetime.now(timezone.utc)-approved <= timedelta(hours=24):
            return "STALE_APPROVAL"
    except (ValueError,TypeError):
        return "APPROVAL_TIMESTAMP_REQUIRED"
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
    if datetime.now(timezone.utc) < KNOWN_COOLDOWN_UNTIL:
        return "TIKTOK_PROVIDER_COOLDOWN"
    event = os.getenv("GITHUB_EVENT_NAME", "")
    slot_id = None
    if event in {"schedule", "workflow_run"}:
        slot_id = publication_slot_id(target)
        if slot_id is None:
            return "OUTSIDE_PUBLISHING_SLOT"
    try:
        claims = active_claims(root)
        if slot_id and any(claim.get("slot_id") == slot_id for claim in claims):
            return "PUBLISHING_SLOT_ALREADY_USED"
        if len(claims) >= MAX_CLAIMS_ROLLING_24H:
            return "PUBLICATION_ROLLING_LIMIT"
    except (ValueError, TypeError, OSError):
        return "BUDGET_STATE_UNVERIFIED"
    configure_destination(target=target)
    try:
        if reconcile_cooldown(root):
            return "TIKTOK_PROVIDER_COOLDOWN"
    except Exception:
        return "PROVIDER_HISTORY_UNVERIFIED"
    # Non-force push is the durable lock. Concurrent workers must not call
    # Buffer if the remote branch moved or a previous attempt already exists.
    persist(root,marker,"CLAIMED",digest,target=target,slot_id=slot_id)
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
        primary_status = run(args.media_checkout)
        print(json.dumps({"status": primary_status}))
        if primary_status not in {"SCHEDULED", "NO_APPROVED_MEDIA", "EXISTING_DELIVERY_LOCK_RECONCILE_ONLY",
                                  "PUBLICATION_ROLLING_LIMIT", "TIKTOK_PROVIDER_COOLDOWN",
                                  "OUTSIDE_PUBLISHING_SLOT", "PUBLISHING_SLOT_ALREADY_USED"}:
            raise SystemExit(2)
    except Exception as exc:
        print(json.dumps({"status":"BLOCKED","error_type":type(exc).__name__}))
        raise SystemExit(2)
