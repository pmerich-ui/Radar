"""Optional daily, read-only performance feedback. Never a publishing gate."""
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from .buffer_worker import TARGET_CHANNELS, delivery_marker
from .publication_verifier import read_claims

def stamp(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("MISSING_TIMEZONE")
    return dt

def day(now):
    return now.astimezone(ZoneInfo("Europe/Zurich")).date().isoformat()

def metric(node, key):
    matches = [m for m in node.get("metrics") or [] if m.get("type") == key and m.get("unit") == "count"]
    if len(matches) != 1:
        return None
    value = matches[0].get("value")
    return value if type(value) in (int, float) and math.isfinite(value) and value >= 0 else None

def classify(nodes, target, claims, now):
    """Only mature, fresh, real videos from our durable publisher claims.
    100 views/post and 3 seconds are operational experiment thresholds,
    not benchmarks or conversion predictions. Never interpret absent data as zero.
    """
    total_views, weighted, weak = 0, 0.0, {}
    for node in nodes:
        try:
            if (node["id"] not in claims or node["status"] != "sent"
                    or node["channelId"] != TARGET_CHANNELS[target][1]
                    or not any(a.get("__typename") == "VideoAsset" for a in node["assets"])):
                continue
            sent, updated = stamp(node["sentAt"]), stamp(node["metricsUpdatedAt"])
            if not timedelta(days=1) <= now - sent <= timedelta(days=30) or not timedelta(0) <= now - updated <= timedelta(days=2) or updated < sent:
                continue
            views, watch = metric(node, "views"), metric(node, "averageTimeWatched")
            if views is None or watch is None or views < 100 or watch > 3600:
                continue
            total_views += views
            weighted += views * watch
            caption = node.get("text") or ""
            offer = re.search(r"https://pmerich-ui\.github\.io/Radar/\?src="+target+r"&offer=([0-9a-f]{24})#angebote", caption)
            if watch < 3 and offer and caption.startswith("Werbung | Affiliate-Link") and len(weak) < 50:
                # Hash only the provider post id; never persist raw analytics.
                import hashlib
                weak.setdefault(offer.group(1), []).append(hashlib.sha256(node["id"].encode()).hexdigest())
        except (KeyError, ValueError, TypeError, AttributeError):
            continue
    return {"hook": "LOW_RETENTION" if total_views and weighted / total_views < 3
            else "RETENTION_SAMPLE" if total_views else "NO_MATURE_SAMPLE",
            "weak_offers": weak}

def collect(root, now, call):
    results = {}
    for target, (org, channel) in TARGET_CHANNELS.items():
        try:
            claims = set(read_claims(root, channel_handle=target))
            query = ("query { posts(input: {organizationId: " + json.dumps(org)
                + ", filter: {channelIds: [" + json.dumps(channel)
                + "], status: [sent]}}, first: 100) { edges { node { id status channelId text sentAt "
                + "assets { __typename } metrics { type value unit } metricsUpdatedAt } } pageInfo { hasNextPage } } }")
            posts = call(query).get("posts")
            if not isinstance(posts, dict) or not isinstance(posts.get("edges"), list):
                raise ValueError("METRICS_UNAVAILABLE")
            nodes = [edge["node"] for edge in posts["edges"]]
            results[target] = classify(nodes, target, claims, now)
            results[target]["scope"] = "BOUNDED_POST_SAMPLE"
        except Exception:
            results[target] = {"hook": "METRICS_UNAVAILABLE", "weak_offers": {}}
    return {"date": day(now), "channels": results}

def feedback(root, now):
    try:
        path = Path(os.environ.get("RUNNER_TEMP", "")) / "conversion-feedback.json"
        if path.is_file():
            data = json.loads(path.read_text())
        else:
            data = json.loads((Path(root) / "state/hourly-health.json").read_text()).get("conversion_feedback", {})
        if data.get("date") != day(now) or not isinstance(data.get("channels"), dict):
            return {}
        return {target: value for target, value in data["channels"].items()
                if target in TARGET_CHANNELS and isinstance(value, dict)}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}

def retry_variant(root, key, target, offer, hints):
    """One new creative only after the exact prior base creative was sent
    and was actually measured as weak. No lock is removed or reset.
    """
    import hashlib
    try:
        old = json.loads((Path(root) / "content-locks" / (key + ".json")).read_text())
        mark = json.loads(delivery_marker(root, old["sha256"], target).read_text())
        return (mark.get("status") == "SCHEDULED" and mark.get("sha256") == old["sha256"] and old.get("content_key") == key
                and hashlib.sha256(mark["post_id"].encode()).hexdigest()
                in hints.get(target, {}).get("weak_offers", {}).get(offer, []))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False

def main():
    from .buffer_api import call
    root = Path("media-worktree")
    now = datetime.now(timezone.utc)
    try:
        prior = json.loads((root / "state/hourly-health.json").read_text()).get("conversion_feedback", {})
    except (OSError, ValueError, AttributeError):
        prior = {}
    result = prior if prior.get("date") == day(now) else collect(root, now, call)
    (Path(os.environ["RUNNER_TEMP"]) / "conversion-feedback.json").write_text(json.dumps(result))
    print("CONVERSION_FEEDBACK_" + ("REUSED" if result is prior else "READ_ATTEMPTED"))
    for target, signal in result.get("channels", {}).items():
        print(target, signal.get("hook", "METRICS_UNAVAILABLE"))

if __name__ == "__main__":
    main()
