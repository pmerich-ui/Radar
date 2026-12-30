"""Record public operating counts after publication, never retry a mutation."""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from .buffer_worker import git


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
    scheduled = event == "schedule"
    # Only the hourly schedule is a scheduled production interval. A workflow_run
    # is a follow-up trigger from another workflow, not another scheduled slot.
    # Counting it as idle inflated the counter (67 in the 30 Dec production state)
    # and made the 24-idle-run failure threshold fire prematurely.
    automatic = scheduled
    guide = read("guide-result.json").get("status")
    last = state.get("last_schedule")
    gap = bool(scheduled and last and
               (now - datetime.fromisoformat(last)).total_seconds() > 7200)
    status = delivery.get("status", "MISSING")
    # Rebuild the consecutive idle-schedule count from durable event history.
    # The old stored counter included workflow_run events and had drifted to 67.
    # Ignore non-schedule events and stop at the most recent successful schedule.
    trailing_idle = 0
    for previous in reversed(state.get("history", [])):
        if previous.get("scheduled") is not True:
            continue
        if previous.get("delivery") == "SCHEDULED":
            break
        trailing_idle += 1
    empty = 0 if status == "SCHEDULED" else trailing_idle + int(scheduled)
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
    state.update(last_schedule=now.isoformat() if scheduled else last,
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
