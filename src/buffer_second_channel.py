"""A second TikTok target within the single, existing serial Buffer worker.

A second-channel attempt is strictly conditional on the primary delivery
having a durable SCHEDULED receipt. No replay of historical generic tips.
This module never runs as its own GitHub job or scheduler.
"""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import hashlib
import json
import os
import re
import tempfile

from . import buffer_delivery
from .buffer_worker import (
    TARGET, git, configure_destination, active_claims,
    MAX_CLAIMS_ROLLING_24H, reconcile_cooldown,
)
from .buffer_delivery import deliver, ProviderCooldown

SECONDARY = "erco227"
SECONDARY_ID = "6aeccdabe29c69a17173a06c"
SECONDARY_BUDGET = "state/buffer-secondary-publication-budget.json"
SECONDARY_COOLDOWN = "state/tiktok-secondary-cooldown.json"
SECONDARY_MAX_ROLLING_24H = 3


def _read_state(path, default):
    if not path.exists():
        return default
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 100000:
        raise ValueError("INVALID_SECONDARY_STATE")
    return json.loads(path.read_text(encoding="utf-8"))


def _secondary_claims(root, now):
    path = root / SECONDARY_BUDGET
    doc = _read_state(path, {"version": 1, "claims": []})
    if not isinstance(doc, dict) or doc.get("version") != 1 or not isinstance(doc.get("claims"), list):
        raise ValueError("INVALID_SECONDARY_BUDGET")
    seen, active = set(), []
    for claim in doc["claims"]:
        if not isinstance(claim, dict) or not re.fullmatch("[0-9a-f]{64}", str(claim.get("sha256", ""))):
            raise ValueError("INVALID_SECONDARY_CLAIM")
        moment = datetime.fromisoformat(str(claim.get("at", "")).replace("Z", "+00:00"))
        if moment.tzinfo is None or moment > now + timedelta(minutes=1):
            raise ValueError("INVALID_SECONDARY_CLAIM")
        if now - moment < timedelta(hours=24):
            if claim["sha256"] in seen:
                raise ValueError("DUPLICATE_SECONDARY_CLAIM")
            seen.add(claim["sha256"])
            active.append({"sha256": claim["sha256"], "at": moment.isoformat()})
    if len(active) > SECONDARY_MAX_ROLLING_24H:
        raise ValueError("SECONDARY_BUDGET_EXCEEDED")
    return active


def _commit(root, marker, record, *, claim=False):
    marker.parent.mkdir(parents=True, exist_ok=True)
    if marker.exists() and claim:
        raise ValueError("SECONDARY_LOCK_EXISTS")
    record = {k: v for k, v in record.items()
              if k in {"sha256", "status", "channel_handle", "post_id", "asset_id", "due_at"}
              and isinstance(v, str)}
    marker.write_text(json.dumps(record, sort_keys=True) + "\n", encoding="utf-8")
    paths = [str(marker.relative_to(root))]
    if claim:
        budget = root / SECONDARY_BUDGET
        claims = _secondary_claims(root, datetime.now(timezone.utc))
        if len(claims) >= SECONDARY_MAX_ROLLING_24H:
            raise ValueError("SECONDARY_ROLLING_LIMIT")
        claims.append({"sha256": record["sha256"], "at": datetime.now(timezone.utc).isoformat()})
        budget.parent.mkdir(parents=True, exist_ok=True)
        budget.write_text(json.dumps({"version": 1, "claims": claims}) + "\n", encoding="utf-8")
        paths.append(str(budget.relative_to(root)))
    git(root, "add", "--", *paths)
    git(root, "-c", "user.name=DealRadar delivery",
        "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
        "commit", "-m", "Secondary TikTok " + record["status"] + " " + record["sha256"][:12])
    # Non-force push is the sole cross-run serialisation guard.
    git(root, "push", "origin", "HEAD:refs/heads/dealradar-media")


def run_secondary(checkout, *, now=None):
    root = Path(checkout).resolve()
    now = now or datetime.now(timezone.utc)
    receipt = root / "ready/receipt.json"
    if not receipt.is_file() or receipt.is_symlink():
        return "SECONDARY_NO_READY_RECEIPT"
    media = [root / "ready" / name for name in
             ("video.mp4", "image.png", "image.jpg", "image.jpeg")
             if (root / "ready" / name).is_file()]
    if len(media) != 1 or media[0].is_symlink():
        return "SECONDARY_NO_UNAMBIGUOUS_MEDIA"
    if not os.getenv("BUFFER_API_KEY"):
        return "SECONDARY_BUFFER_UNCONFIGURED"
    digest = hashlib.sha256(media[0].read_bytes()).hexdigest()
    evidence = json.loads(receipt.read_text(encoding="utf-8"))
    if evidence.get("sha256") != digest or evidence.get("channel_handle") != TARGET:
        return "SECONDARY_MEDIA_HASH_MISMATCH"
    # Only real independently verified offers; historical generic shopping
    # tips must not be cross-posted by scheduled automation.
    if evidence.get("affiliate_ad") is not True:
        return "SECONDARY_NOT_A_VERIFIED_AFFILIATE_AD"
    mandatory = ("rights_verified", "facts_verified", "publication_authorized",
                 "price_verified", "delivery_verified", "affiliate_verified", "disclosure_verified")
    if any(evidence.get(key) is not True for key in mandatory):
        return "SECONDARY_AFFILIATE_EVIDENCE_REQUIRED"
    primary = root / "delivery-locks" / (digest + ".json")
    primary_record = _read_state(primary, None)
    if (not isinstance(primary_record, dict) or primary_record.get("sha256") != digest
            or primary_record.get("status") != "SCHEDULED" or not primary_record.get("post_id")):
        return "SECONDARY_PRIMARY_NOT_CONFIRMED"
    marker = root / "delivery-locks" / (digest + "." + SECONDARY + ".json")
    if marker.exists():
        return "SECONDARY_EXISTING_DELIVERY_LOCK"
    try:
        approved = datetime.fromisoformat(evidence["approved_at"].replace("Z", "+00:00"))
        if approved.tzinfo is None or not timedelta(0) <= now - approved <= timedelta(hours=24):
            return "SECONDARY_STALE_APPROVAL"
        if len(_secondary_claims(root, now)) >= SECONDARY_MAX_ROLLING_24H:
            return "SECONDARY_ROLLING_LIMIT"
        cooldown = _read_state(root / SECONDARY_COOLDOWN, None)
        if cooldown is not None:
            until = datetime.fromisoformat(cooldown["until"])
            if until.tzinfo is None:
                return "SECONDARY_COOLDOWN_UNVERIFIED"
            if now < until:
                return "SECONDARY_COOLDOWN"
    except (ValueError, KeyError, TypeError, OSError):
        return "SECONDARY_STATE_UNVERIFIED"
    # Resolve an exact approved account. Separate channel identity and
    # provider error history, while preserving the original publisher.
    try:
        configure_destination(target=SECONDARY)
        if buffer_delivery.CHANNEL != SECONDARY_ID:
            return "SECONDARY_TARGET_MISMATCH"
        if reconcile_cooldown(root, cooldown_file=SECONDARY_COOLDOWN,
                              known_cooldown=datetime(2000, 1, 1, tzinfo=timezone.utc)):
            return "SECONDARY_COOLDOWN"
    except Exception:
        return "SECONDARY_PROVIDER_HISTORY_UNVERIFIED"
    _commit(root, marker, {"sha256": digest, "channel_handle": SECONDARY,
                            "status": "CLAIMED"}, claim=True)
    try:
        with tempfile.TemporaryDirectory() as folder:
            private = Path(folder) / "receipt.json"
            evidence["channel_id"] = SECONDARY_ID
            if "https://pmerich-ui.github.io/Radar/?src=dy3ko4nveu0o" in evidence.get("caption", ""):
                evidence["caption"] = evidence["caption"].replace(
                    "https://pmerich-ui.github.io/Radar/?src=dy3ko4nveu0o",
                    "https://pmerich-ui.github.io/Radar/?src=erco227")
            private.write_text(json.dumps(evidence), encoding="utf-8")
            result = deliver(media[0], private, Path(folder) / "delivery.sqlite")
        status = "SCHEDULED" if result.get("status") == "SCHEDULED" else "RECONCILIATION_REQUIRED"
    except ProviderCooldown:
        cooldown = root / SECONDARY_COOLDOWN
        cooldown.parent.mkdir(parents=True, exist_ok=True)
        cooldown.write_text(json.dumps({"until": (now + timedelta(hours=24)).isoformat()}) + "\n", encoding="utf-8")
        git(root, "add", "--", str(cooldown.relative_to(root)))
        status, result = "RECONCILIATION_REQUIRED", {}
    except Exception:
        status, result = "RECONCILIATION_REQUIRED", {}
    public = {"sha256": digest, "channel_handle": SECONDARY, "status": status}
    if status == "SCHEDULED":
        for key in ("post_id", "asset_id", "due_at"):
            if isinstance(result.get(key), str):
                public[key] = result[key]
    _commit(root, marker, public)
    return "SECONDARY_" + status
