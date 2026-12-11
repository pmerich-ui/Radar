"""Durable, non-sensitive public TikTok URL evidence on the existing media branch.

Buffer 'sent' by itself never counts as TikTok publication. Only URLs returned
by the existing read-only independent public-page check enter this ledger.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

POST_ID = re.compile(r"[A-Za-z0-9_-]{1,96}")
VIDEO_PATH = re.compile(r"/@(?P<channel>dy3ko4nveu0o|erco227)/video/[0-9]{12,24}/?")


def _canonical(url, channel_handle="dy3ko4nveu0o"):
    if not isinstance(url, str) or len(url) > 512:
        raise ValueError("INVALID_TIKTOK_URL")
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.hostname not in {"www.tiktok.com", "tiktok.com"}
            or parts.username or parts.password or parts.port not in (None, 443)
            or not VIDEO_PATH.fullmatch(parts.path)
            or VIDEO_PATH.fullmatch(parts.path).group("channel") != channel_handle):
        raise ValueError("INVALID_TIKTOK_URL")
    return "https://www.tiktok.com" + parts.path.rstrip("/")


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True,
                          text=True, capture_output=True, timeout=45)


def persist_verified(root, audit_result, *, git_call=_git, now=None):
    """Append only independently verified links. Never repost or mutate Buffer."""
    if audit_result.get("status") != "BUFFER_PUBLIC_TIKTOK_CHECKED":
        return "AUDIT_NOT_VERIFIED"
    verified = audit_result.get("verified_posts", [])
    if not isinstance(verified, list) or len(verified) > 3:
        raise ValueError("INVALID_PUBLICATION_AUDIT")
    if not verified:
        return "NO_NEW_PUBLIC_LINKS"
    root = Path(root).resolve()
    path = root / "state/tiktok-publications.json"
    if not path.resolve().is_relative_to(root) or path.is_symlink():
        raise ValueError("INVALID_LEDGER_PATH")
    if git_call(root, "branch", "--show-current").stdout.strip() != "dealradar-media":
        raise ValueError("WRONG_MEDIA_BRANCH")
    if git_call(root, "status", "--porcelain").stdout.strip():
        raise ValueError("DIRTY_MEDIA_CHECKOUT")
    state = {"version": 1, "posts": {}}
    if path.exists():
        if not path.is_file() or path.stat().st_size > 600000:
            raise ValueError("INVALID_LEDGER")
        state = json.loads(path.read_text(encoding="utf-8"))
        if (not isinstance(state, dict) or state.get("version") != 1
                or not isinstance(state.get("posts"), dict)
                or len(state["posts"]) > 10000):
            raise ValueError("INVALID_LEDGER")
        for post_id, record in state["posts"].items():
            if (not isinstance(post_id, str) or not POST_ID.fullmatch(post_id)
                    or not isinstance(record, dict)
                    or record.get("url") != _canonical(record.get("url"), record.get("channel_handle", "dy3ko4nveu0o"))
                    or not isinstance(record.get("verified_at"), str)):
                raise ValueError("INVALID_LEDGER")
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()
    additions = 0
    for item in verified:
        if not isinstance(item, dict):
            raise ValueError("INVALID_PUBLICATION_AUDIT")
        post_id = item.get("post_id")
        if not isinstance(post_id, str) or not POST_ID.fullmatch(post_id):
            raise ValueError("INVALID_POST_ID")
        channel_handle = item.get("channel_handle", "dy3ko4nveu0o")
        if channel_handle not in ("dy3ko4nveu0o", "erco227"):
            raise ValueError("INVALID_CHANNEL_HANDLE")
        url = _canonical(item.get("url"), channel_handle)
        if post_id in state["posts"]:
            if state["posts"][post_id]["url"] != url or state["posts"][post_id].get("channel_handle", "dy3ko4nveu0o") != channel_handle:
                raise ValueError("CONFLICTING_PUBLICATION_URL")
            continue
        state["posts"][post_id] = {"url": url, "verified_at": now, "channel_handle": channel_handle}
        additions += 1
    if not additions:
        return "ALREADY_RECORDED"
    if len(state["posts"]) > 10000:
        raise ValueError("LEDGER_LIMIT")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    git_call(root, "add", "--", str(path.relative_to(root)))
    git_call(root, "-c", "user.name=DealRadar verification",
             "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
             "commit", "-m", "Record independently verified public TikTok URLs")
    git_call(root, "push", "origin", "HEAD:refs/heads/dealradar-media")
    return "PUBLIC_URLS_PERSISTED"
