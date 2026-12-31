"""Record public operating counts after publication, never retry a mutation."""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from .buffer_worker import git, publication_slot_id, TARGET_CHANNELS


def record(root, now):
    path = root / "state/hourly-health.json"
    state = json.loads(path.read_text()) if path.exists() else {}
    temp = Path(os.environ["RUNNER_TEMP"])
    window = int(now.timestamp()) // 21600
    if "--audit-due" in sys.argv:
        if state.get("audit_window") == window:
            raise SystemExit(1)
        (temp / "audit-window").write_text(str(window))
        return
    if (temp / "audit-window").exists():
        state["audit_window"] = int((temp / "audit-window").read_text())
    if git(root,"rev-list","--count","origin/dealradar-media..HEAD").stdout.strip() != "0":
        raise SystemExit("Unpushed media changes require reconciliation")
    def read(name):
        file = temp / name
        return json.loads(file.read_text()) if file.is_file() else {}
    media, delivery = read("media-result.json"), read("delivery-result.json")
    # Optional analytics is never an integrity prerequisite for production.
    try:
        feedback = read("conversion-feedback.json")
        if feedback.get("date"):
            state["conversion_feedback"] = feedback
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    event = os.environ.get("GITHUB_EVENT_NAME")
    status = delivery.get("status", "MISSING")
    non_slot_statuses = {"OUTSIDE_PUBLISHING_SLOT", "PUBLISHING_SLOT_ALREADY_USED"}

    def is_configured_slot(value):
        try:
            stamp = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            return stamp.tzinfo is not None and any(
                publication_slot_id(handle, stamp) is not None for handle in TARGET_CHANNELS
            )
        except (TypeError, ValueError):
            return False

    # A GitHub hourly cron event is not automatically a publishing slot.
    # Count only actual Europe/Zurich slot windows; workflow_run follow-ups
    # never inflate the idle counter.
    in_configured_slot = is_configured_slot(now)
    scheduled = (
        event == "schedule"
        and status not in non_slot_statuses
        and in_configured_slot
    )
    successful_slot = (
        status == "SCHEDULED"
        and event in {"schedule", "workflow_run"}
        and in_configured_slot
    )
    guide = read("guide-result.json").get("status")
    last = state.get("last_schedule")
    gap = bool(scheduled and last and
               (now - datetime.fromisoformat(last)).total_seconds() > 7200)

    # Rebuild the consecutive idle count from actual configured slot times.
    # Ignore old off-slot hourly runs and workflow_run follow-ups. Any successful
    # delivery resets the counter, regardless of which workflow event delivered it.
    trailing_idle = 0
    for previous in reversed(state.get("history", [])):
        if (previous.get("delivery") == "SCHEDULED"
                and previous.get("event") in {"schedule", "workflow_run"}
                and is_configured_slot(previous.get("at"))):
            break
        if previous.get("event") != "schedule" or not is_configured_slot(previous.get("at")):
            continue
        if previous.get("delivery") in non_slot_statuses:
            continue
        trailing_idle += 1
    empty = 0 if successful_slot else trailing_idle + int(scheduled)
    item = dict(at=now.isoformat(), run=os.environ["GITHUB_RUN_ID"], scheduled=scheduled,
                event=event, guide=guide, delivery=status, images=media.get("images_rendered"),
                videos=(media.get("videos_rendered") or 0) + int(guide == "STAGED"),
                catalog_sync=(temp / "catalog-synced.flag").is_file(), gap=bool(gap))
    # Distinguish commercial scheduling from generic content and public posts.
    # The current ready receipt is only credited for a new successful schedule.
    if status == "SCHEDULED":
        ready = json.loads((root / "ready/receipt.json").read_text())
        if ready.get("affiliate_ad") is True:
            item["affiliate_offer_scheduled"] = ready.get("offer_id")
        elif ready.get("affiliate_ad") is False:
            item["guide_scheduled"] = True
    item["affiliate_images_rendered"] = media.get("images_rendered") or 0
    item["affiliate_videos_rendered"] = media.get("videos_rendered") or 0
    try:
        from .v17_advisor import diagnose
        item["v17_advice"] = diagnose(media, status, item["catalog_sync"], empty)
    except Exception:
        pass
    state.update(last_schedule=now.isoformat() if successful_slot or scheduled else last,
                 without_new_schedule=empty, history=(state.get("history", [])+[item])[-48:])
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(state, indent=2)+"\n")
    git(root,"add","--","state/hourly-health.json")
    git(root,"-c","user.name=DealRadar","-c","user.email=41898282+github-actions[bot]@users.noreply.github.com",
        "commit","--only","-m","Record hourly production outcome","--","state/hourly-health.json")
    git(root,"push","origin","HEAD:dealradar-media")
    print(json.dumps(item))
    if gap:
        print("::warning::Scheduled production interval exceeded two hours")
    if empty == 6:
        print("::warning::Six scheduled runs without a new Buffer schedule")
    if empty >= 24:
        print("::warning::24 or more scheduled runs without a new Buffer schedule; product supply requires intervention")
    # A lack of eligible products is a commercial supply issue, not a code/CI
    # failure. Keep telemetry-integrity failures fatal, but don't turn an empty
    # verified catalog into a permanently failing publisher workflow.
    if not item["catalog_sync"] or not media or not delivery:
        raise SystemExit("Production telemetry missing or incomplete")


if __name__ == "__main__":
    record(Path("media-worktree"), datetime.now(timezone.utc))
