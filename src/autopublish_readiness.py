"""Read-only readiness report for the existing dual-channel Buffer publisher."""
from __future__ import annotations
import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .buffer_worker import TARGET_CHANNELS, MAX_CLAIMS_ROLLING_24H

CONFIG = Path("config/tiktok_channels.json")
EVIDENCE_MAX_AGE = timedelta(days=7)


def check(config_path: Path = CONFIG, *, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("READINESS_TIMEZONE_REQUIRED")
    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    schedule = cfg["schedule"]
    slots = schedule["channels"]
    rows = cfg["channels"]
    handles = {row["handle"] for row in rows}
    expected_handles = set(TARGET_CHANNELS)
    schedule_ok = (
        schedule["timezone"] == "Europe/Zurich"
        and schedule.get("mode") == "existing_hourly_serial_worker"
        and schedule.get("same_video_two_channels") is False
        and type(schedule.get("max_posts_rolling_24h_combined")) is int
        and 1 <= schedule["max_posts_rolling_24h_combined"] <= MAX_CLAIMS_ROLLING_24H
        and len(slots) == 2
        and {slot.get("handle") for slot in slots} == expected_handles
        and all(slot.get("creative_variants") == "distinct" for slot in slots)
        and all(isinstance(slot.get("local_times"), list) and slot["local_times"]
                and all(isinstance(t, str) and re.fullmatch(r"(?:[01]\\d|2[0-3]):[0-5]\\d", t) for t in slot["local_times"])
                for slot in slots)
        and len({t for slot in slots for t in slot["local_times"]}) ==
            sum(len(slot["local_times"]) for slot in slots)
        and sum(len(slot["local_times"]) for slot in slots) ==
            schedule.get("max_posts_rolling_24h_combined")
        and handles == expected_handles
    )
    ZoneInfo(schedule["timezone"])
    channels = {}
    blockers = []
    if not schedule_ok:
        blockers.append("INVALID_SCHEDULE_OR_CHANNEL_MAPPING")
    if not cfg["publication"].get("enabled"):
        blockers.append("PUBLICATION_DISABLED")

    for row in rows:
        handle = row["handle"]
        expected = TARGET_CHANNELS.get(handle)
        channel_match = expected == (
            row.get("buffer_organization_id"),
            row.get("buffer_channel_id"),
        )
        provider = row.get("publishing_provider", "pending")
        authorized = provider == "buffer" and row.get("api_authorized") is True and channel_match
        verified_urls = row.get("verified_public_urls", 0)
        try:
            verified_at = datetime.fromisoformat(str(row.get("last_verified_at", "")).replace("Z", "+00:00"))
            evidence_fresh = (
                verified_at.tzinfo is not None
                and timedelta(0) <= now - verified_at <= EVIDENCE_MAX_AGE
            )
        except (TypeError, ValueError):
            evidence_fresh = False
        upload_tested = (
            row.get("upload_end_to_end_tested") is True
            and type(verified_urls) is int and verified_urls > 0
            and evidence_fresh and authorized
        )
        channels[handle] = {
            "configured": True,
            "provider": provider,
            "provider_authorized": authorized,
            "channel_id_matches_worker": channel_match,
            "verified_public_urls": verified_urls if type(verified_urls) is int else 0,
            "verification_fresh": evidence_fresh,
            "upload_end_to_end_tested": upload_tested,
        }
        if not authorized:
            blockers.append(f"BUFFER_CHANNEL_NOT_VERIFIED:{handle}")
        if not upload_tested:
            blockers.append(f"RECENT_PUBLICATION_EVIDENCE_REQUIRED:{handle}")

    return {
        "ready": not blockers,
        "schedule_valid": schedule_ok,
        "timezone": schedule["timezone"],
        "max_posts_rolling_24h_combined": schedule.get("max_posts_rolling_24h_combined"),
        "channels": channels,
        "blockers": blockers,
        "publication_attempted": False,
    }


if __name__ == "__main__":
    print(json.dumps(check(), indent=2, ensure_ascii=False))
