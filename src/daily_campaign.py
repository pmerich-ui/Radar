"""Independent daily media production; only the existing serialized worker publishes.

Persist only semantic hashes, not original images, private manifests or links.
A render count is not a publication or a retained media file.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo
from .verified_product_media import _run_kind, run_dual
from .buffer_worker import PRIMARY_TARGET, TARGET

GOALS = {"image": 50, "video": 10}
VIDEO_PER_RUN = 3

def load_state(path, day):
    if not path.exists():
        return {"date": day, "image": {}, "video": {}}
    if path.stat().st_size > 100_000:
        raise ValueError("DAILY_MEDIA_STATE_TOO_LARGE")
    doc = json.loads(path.read_text())
    if not isinstance(doc, dict) or not isinstance(doc.get("date"), str):
        raise ValueError("DAILY_MEDIA_STATE_INVALID")
    if doc["date"] != day:
        return {"date": day, "image": {}, "video": {}}
    for kind, limit in GOALS.items():
        items = doc.get(kind)
        if (not isinstance(items, dict) or len(items) > limit or
            any(not re.fullmatch(r"[a-f0-9]{64}", k) or not isinstance(v, str)
                or not re.fullmatch(r"[a-f0-9]{64}", v) for k,v in items.items())):
            raise ValueError("DAILY_MEDIA_STATE_INVALID")
    return doc

def prefer_image_slot(checkout, now):
    """After a video, prioritize a still regardless of the hour.
    The existing worker remains the only authority for slot availability.
    """
    try:
        if (Path(checkout) / "ready" / "video.mp4").is_file():
            return True
    except OSError:
        pass
    return now.hour % 3 != 0


def run_daily(feed, evidence, output, checkout, *, state_path, priority_path=None,
              now=None, stage_media=None):
    now = now or datetime.now(timezone.utc)
    day = now.astimezone(ZoneInfo("Europe/Zurich")).date().isoformat()
    path = Path(state_path)
    try:
        state = load_state(path, day)
    except (OSError, ValueError, TypeError):
        # Corrupt production statistics must not disable the authorized publisher.
        # Leave the bad ledger untouched for diagnosis; use the normal verified path.
        options = dict(now=now, priority_path=priority_path, scripted=True,
                       prefer_image=prefer_image_slot(checkout, now), require_photo=True, render_limit=3)
        if stage_media is not None:
            options["stage_media"] = stage_media
        return {**run_dual(feed, evidence, output, checkout, **options),
                "daily_count_status": "DAILY_STATE_INVALID"}
    before = {kind: len(state[kind]) for kind in GOALS}
    def record(kind, key, digest):
        items = state[kind]
        if len(items) < GOALS[kind] and key not in items and digest not in items.values():
            items[key] = digest
    failures = 0
    # Images never depend on video generation, provider credits or an open ready slot.
    # The primary gets first choice; the secondary follows with its own creative.
    try:
        for kind in ("image", "video"):
            remaining = min(GOALS[kind] - len(state[kind]), VIDEO_PER_RUN if kind == "video" else GOALS[kind])
            initial = len(state[kind])
            for target in (PRIMARY_TARGET, TARGET):
                limit = remaining - (len(state[kind]) - initial)
                if limit <= 0:
                    break
                try:
                    result = _run_kind(feed, evidence, output, checkout, now=now,
                        priority_path=priority_path, kind=kind, scripted=True, target=target,
                        stage_media=None, require_photo=True, batch_seen=state[kind],
                        render_limit=limit, rendered=record)
                    failures += result.get("render_failures", 0)
                except Exception as exc:
                    # Batch production is optional; the other format and the
                    # verified delivery path must still get their own attempt.
                    failures += 1
                    print("OPTIONAL_BATCH_FAILURE", kind, type(exc).__name__, file=__import__("sys").stderr)
        # Use the existing handoff logic (not a new publisher), favor images in two
        # of every three hourly slots while keeping fully scripted video available.
        options = dict(now=now, priority_path=priority_path, scripted=True,
                       prefer_image=prefer_image_slot(checkout, now), require_photo=True,
                       render_limit=3, rendered=record)
        if stage_media is not None:
            options["stage_media"] = stage_media
        delivery = run_dual(feed, evidence, output, checkout, **options)
        return {**delivery, "daily_date":day, "daily_images_rendered":len(state["image"]),
                "daily_videos_rendered":len(state["video"]),
                "new_distinct_images":len(state["image"])-before["image"],
                "new_distinct_videos":len(state["video"])-before["video"],
                "batch_render_failures":failures}
    finally:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, sort_keys=True)+"\n")
        tmp.replace(path)
