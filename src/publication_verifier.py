"""Read-only Buffer receipt reconciliation. Never equate a Buffer send with a public TikTok URL."""
import json
from datetime import datetime, timezone
import os
import re
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener
from .awin_promotions import NoRedirect


class IncompleteProviderHistory(ValueError):
    pass


def provider_posts(call, organization_id, channel_id, status):
    """Return complete scoped post results in one read-only provider query."""
    if status not in ("sent", "error"):
        raise ValueError("INVALID_STATUS")
    fields = "id status externalLink" if status == "sent" else "id status"
    records, cursors = {}, set()
    after = None
    for _page in range(10):
        cursor_arg = ", after: " + json.dumps(after) if after is not None else ""
        query = (
            "query { posts(input: {organizationId: " + json.dumps(organization_id)
            + ", filter: {channelIds: [" + json.dumps(channel_id)
            + "], status: [" + status + "]}}, first: 100" + cursor_arg
            + ") { edges { node { " + fields
            + " } } pageInfo { hasNextPage endCursor } } }"
        )
        posts = call(query).get("posts")
        if (not isinstance(posts, dict) or not isinstance(posts.get("edges"), list)
                or not isinstance(posts.get("pageInfo"), dict)
                or type(posts["pageInfo"].get("hasNextPage")) is not bool):
            raise IncompleteProviderHistory("PROVIDER_HISTORY_INCOMPLETE")
        for edge in posts["edges"]:
            node = edge.get("node") if isinstance(edge, dict) else None
            if (not isinstance(node, dict) or not isinstance(node.get("id"), str)
                    or node.get("status") != status or node["id"] in records):
                raise IncompleteProviderHistory("PROVIDER_HISTORY_INVALID")
            external = node.get("externalLink")
            if external is not None and not isinstance(external, str):
                raise IncompleteProviderHistory("INVALID_EXTERNAL_LINK")
            records[node["id"]] = external
        if not posts["pageInfo"]["hasNextPage"]:
            return records
        after = posts["pageInfo"].get("endCursor")
        if not isinstance(after, str) or not after or after in cursors:
            raise IncompleteProviderHistory("PROVIDER_HISTORY_INCOMPLETE")
        cursors.add(after)
    raise IncompleteProviderHistory("PROVIDER_HISTORY_PAGE_LIMIT")


def provider_ids(call, organization_id, channel_id, status):
    """Compatibility helper for existing read-only provider status tests."""
    return set(provider_posts(call, organization_id, channel_id, status))


def check_public_tiktok_url(url, opener=None, channel_handle="dy3ko4nveu0o"):
    """Independently test a claimed public TikTok page, never infer from Buffer."""
    if not isinstance(url, str) or len(url) > 512:
        return False
    p = urlsplit(url)
    if (p.scheme != "https" or p.hostname not in ("www.tiktok.com", "tiktok.com")
            or p.username or p.password or p.port not in (None, 443)):
        return False
    if channel_handle not in ("dy3ko4nveu0o", "erco227"):
        return False
    match = re.fullmatch(r"/@" + re.escape(channel_handle) + r"/video/(\d{12,24})/?", p.path)
    if not match:
        return False
    # Do not forward tracking query strings, cookies or credentials.
    clean = "https://www.tiktok.com" + p.path
    if opener is None:
        opener = build_opener(NoRedirect()).open
    try:
        with opener(Request(clean, headers={"User-Agent": "Mozilla/5.0 (compatible; DealRadarPublicCheck/1.0)"}), timeout=12) as response:
            if response.status != 200 or "text/html" not in response.headers.get("Content-Type", ""):
                return False
            body = response.read(524288).decode("utf-8", errors="replace")
            return match.group(1) in body and channel_handle in body
    except (OSError, ValueError, TypeError):
        return False


def read_claims(root, channel_handle="dy3ko4nveu0o"):
    """Only trust durable locks, not the staged receipt or a transient local DB."""
    locks = Path(root) / "delivery-locks"
    if not locks.is_dir():
        return []
    claims = []
    for marker in sorted(locks.glob("*.json")):
        if re.fullmatch(r"[a-f0-9]{64}\.erco227\.json", marker.name):
            if channel_handle != "erco227":
                continue
            expected_digest = marker.name[:64]
        elif re.fullmatch(r"[a-f0-9]{64}\.json", marker.name):
            if channel_handle != "dy3ko4nveu0o":
                continue
            expected_digest = marker.name[:64]
        else:
            raise ValueError("INVALID_DELIVERY_LOCK")
        record = json.loads(marker.read_text(encoding="utf-8"))
        if not isinstance(record, dict) or record.get("sha256") != expected_digest:
            raise ValueError("INVALID_DELIVERY_LOCK")
        if record.get("status") == "SCHEDULED":
            post_id = record.get("post_id")
            if not isinstance(post_id, str) or not post_id:
                raise ValueError("MISSING_POST_ID")
            claims.append(post_id)
    if len(set(claims)) != len(claims):
        raise ValueError("DUPLICATE_POST_ID")
    return claims


def audit(root, call=None, destination=None, link_checker=check_public_tiktok_url, *, channel_handle="dy3ko4nveu0o"):
    """No publish mutation, no TikTok URL inference, and no credential logging."""
    claims = read_claims(root, channel_handle=channel_handle)
    if not claims:
        return {"status": "NO_SCHEDULED_POSTS", "claims": 0}
    if not os.getenv("BUFFER_API_KEY") and call is None:
        return {"status": "BUFFER_CONFIGURATION_MISSING", "claims": len(claims)}
    try:
        if destination is None:
            from .buffer_worker import configure_destination
            from . import buffer_delivery
            configure_destination(target=channel_handle)
            destination = (buffer_delivery.ORG, buffer_delivery.CHANNEL)
        if call is None:
            from .buffer_api import call as call
        org, channel = destination
        if not org or not channel:
            raise ValueError("DESTINATION_UNVERIFIED")
        sent = provider_posts(call, org, channel, "sent")
        errors = provider_ids(call, org, channel, "error")
        if set(sent) & errors:
            raise IncompleteProviderHistory("CONFLICTING_POST_STATES")
    except Exception:
        return {"status": "PROVIDER_HISTORY_UNVERIFIED", "claims": len(claims)}
    sent_count = sum(post_id in sent for post_id in claims)
    error_count = sum(post_id in errors for post_id in claims)
    public_candidates = [(pid, sent[pid]) for pid in claims if pid in sent and sent[pid]]
    # Bound external checks; rotate a small window across hourly runs.
    start = (datetime.now(timezone.utc).hour * 3) % max(1, len(public_candidates))
    window = (public_candidates[start:] + public_candidates[:start])[:3]
    verified_posts = [{"post_id": pid, "url": url, **({"channel_handle": channel_handle} if channel_handle == "erco227" else {})}
                      for pid, url in window if (link_checker(url) if channel_handle == "dy3ko4nveu0o"
                                                  else link_checker(url, channel_handle=channel_handle))]
    verified = [item["url"] for item in verified_posts]
    return {
        "status": "BUFFER_PUBLIC_TIKTOK_CHECKED",
        "claims": len(claims),
        "buffer_sent": sent_count,
        "buffer_error": error_count,
        "buffer_not_confirmed": len(claims) - sent_count - error_count,
        "tiktok_urls_from_buffer": len(public_candidates),
        "tiktok_urls_checked": len(window),
        "public_tiktok_urls_verified": len(verified),
        "verified_urls": verified,
        "verified_posts": verified_posts,
    }


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("media_checkout")
    args = parser.parse_args()
    try:
        primary = audit(args.media_checkout, channel_handle="erco227")
        secondary = audit(args.media_checkout, channel_handle="dy3ko4nveu0o")
        for result in (primary, secondary):
            if result.get("verified_posts"):
                from .publication_evidence_store import persist_verified
                result["durable_publication_evidence"] = persist_verified(args.media_checkout, result)
        print(json.dumps({"primary": primary, "secondary": secondary}, sort_keys=True))
        if any(result.get("status") in {"PROVIDER_HISTORY_UNVERIFIED", "BUFFER_CONFIGURATION_MISSING"} for result in (primary, secondary)):
            return 2
    except Exception as exc:
        print(json.dumps({"status": "LOCK_HISTORY_INVALID", "error_type": type(exc).__name__}))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
