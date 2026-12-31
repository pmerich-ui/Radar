"""Convert GitHub's UTC cron entries into stable Swiss local render slots."""
from datetime import datetime

# GitHub Actions cron is UTC. Separate expressions let the workflow identify
# which of the two seasonal UTC schedules fired without guessing from runner time.
UTC_SLOTS_BY_OFFSET = {
    1: {"0 7 * * *": 8, "0 12 * * *": 13, "0 18 * * *": 19},  # CET
    2: {"0 6 * * *": 8, "0 11 * * *": 13, "0 17 * * *": 19},  # CEST
}


def scheduled_local_hour(event_schedule: str | None, now: datetime) -> int | None:
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("A timezone-aware datetime is required")
    offset = now.utcoffset().total_seconds() / 3600
    if offset not in UTC_SLOTS_BY_OFFSET:
        return None
    return UTC_SLOTS_BY_OFFSET[int(offset)].get(event_schedule)


def render_enabled(event_name: str, event_schedule: str | None, now: datetime) -> bool:
    if event_name == "workflow_dispatch":
        return True
    return scheduled_local_hour(event_schedule, now) is not None
