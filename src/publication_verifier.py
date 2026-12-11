"""Read-only Buffer receipt reconciliation. Never equate a Buffer send with a public TikTok URL."""
import json
import os
import re
from pathlib import Path


class IncompleteProviderHistory(ValueError):
    pass


def provider_ids(call, organization_id, channel_id, status):
    """Read one complete provider page; fail closed rather than miss older posts."""
    if status not in ("sent", "error"):
        raise ValueError("INVALID_STATUS")
    query = (
        "query { posts(input: {organizationId: " + json.dumps(organization_id)
        + ", filter: {channelIds: [" + json.dumps(channel_id)
        + "], status: [" + status + "]}}, first: 100) { edges { node { id status } } "
        "pageInfo { hasNextPage } } }"
    )
    posts = call(query).get("posts")
    if (not isinstance(posts, dict) or not isinstance(posts.get("edges"), list)
            or not isinstance(posts.get("pageInfo"), dict)
            or posts["pageInfo"].get("hasNextPage") is not False):
        raise IncompleteProviderHistory("PROVIDER_HISTORY_INCOMPLETE")
    ids = set()
    for edge in posts["edges"]:
        node = edge.get("node") if isinstance(edge, dict) else None
        if (not isinstance(node, dict) or not isinstance(node.get("id"), str)
                or node.get("status") != status or node["id"] in ids):
            raise IncompleteProviderHistory("PROVIDER_HISTORY_INVALID")
        ids.add(node["id"])
    return ids


def read_claims(root):
    """Only trust durable locks, not the staged receipt or a transient local DB."""
    locks = Path(root) / "delivery-locks"
    if not locks.is_dir():
        return []
    claims = []
    for marker in sorted(locks.glob("*.json")):
        if not re.fullmatch(r"[a-f0-9]{64}\.json", marker.name):
            raise ValueError("INVALID_DELIVERY_LOCK")
        record = json.loads(marker.read_text(encoding="utf-8"))
        if not isinstance(record, dict) or record.get("sha256") != marker.stem:
            raise ValueError("INVALID_DELIVERY_LOCK")
        if record.get("status") == "SCHEDULED":
            post_id = record.get("post_id")
            if not isinstance(post_id, str) or not post_id:
                raise ValueError("MISSING_POST_ID")
            claims.append(post_id)
    if len(set(claims)) != len(claims):
        raise ValueError("DUPLICATE_POST_ID")
    return claims


def audit(root, call=None, destination=None):
    """No publish mutation, no TikTok URL inference, and no credential logging."""
    claims = read_claims(root)
    if not claims:
        return {"status": "NO_SCHEDULED_POSTS", "claims": 0}
    if not os.getenv("BUFFER_API_KEY") and call is None:
        return {"status": "BUFFER_CONFIGURATION_MISSING", "claims": len(claims)}
    try:
        if destination is None:
            from .buffer_worker import configure_destination
            from . import buffer_delivery
            configure_destination()
            destination = (buffer_delivery.ORG, buffer_delivery.CHANNEL)
        if call is None:
            from .buffer_api import call as call
        org, channel = destination
        if not org or not channel:
            raise ValueError("DESTINATION_UNVERIFIED")
        sent = provider_ids(call, org, channel, "sent")
        errors = provider_ids(call, org, channel, "error")
        if sent & errors:
            raise IncompleteProviderHistory("CONFLICTING_POST_STATES")
    except Exception:
        return {"status": "PROVIDER_HISTORY_UNVERIFIED", "claims": len(claims)}
    sent_count = sum(post_id in sent for post_id in claims)
    error_count = sum(post_id in errors for post_id in claims)
    return {
        "status": "BUFFER_STATUS_CHECKED_PUBLIC_TIKTOK_UNVERIFIED",
        "claims": len(claims),
        "buffer_sent": sent_count,
        "buffer_error": error_count,
        "buffer_not_confirmed": len(claims) - sent_count - error_count,
        "public_tiktok_urls_verified": 0,
    }


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("media_checkout")
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.media_checkout), sort_keys=True))
    except Exception as exc:
        print(json.dumps({"status": "LOCK_HISTORY_INVALID", "error_type": type(exc).__name__}))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
