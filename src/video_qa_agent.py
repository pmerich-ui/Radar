"""Independent video and audio QA. Technical PASS is never publication approval."""
import json
import math
import re
import subprocess
from pathlib import Path


def inspect(path):
    def blocked(reason, **extra):
        return {"status": "BLOCKED", "reason": reason, "publishable": False, **extra}

    file = Path(path)
    if not file.is_file() or file.suffix.lower() != ".mp4":
        return blocked("MP4_MISSING")
    try:
        raw = subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries",
            "format=duration:stream=codec_name,codec_type,width,height,r_frame_rate,pix_fmt",
            "-of", "json", str(file)], text=True, timeout=30)
        info = json.loads(raw)
        video = next(s for s in info["streams"] if s["codec_type"] == "video")
        num, den = map(int, video["r_frame_rate"].split("/"))
        duration = float(info["format"]["duration"])
        if not (math.isfinite(duration) and 15 <= duration <= 20.1 and den > 0
                and 23 <= num / den <= 60 and video.get("codec_name") == "h264"
                and video.get("pix_fmt") == "yuv420p"
                and (video.get("width"), video.get("height")) == (1080, 1920)):
            return blocked("VIDEO_SPEC_MISMATCH", duration_seconds=duration)
        if not any(s.get("codec_type") == "audio" for s in info["streams"]):
            return blocked("AUDIO_MISSING")
        # Decode both streams, not just metadata; treat decoding errors as failures.
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(file),
                        "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"],
                       check=True, capture_output=True, timeout=120)
        audio = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(file),
                                "-map", "0:a:0", "-vn", "-af",
                                "volumedetect,silencedetect=noise=-45dB:d=1", "-f", "null", "-"],
                               check=True, capture_output=True, text=True, timeout=120).stderr
        mean = re.search(r"mean_volume:\s*(-?(?:\d+(?:\.\d+)?|inf)) dB", audio)
        peak = re.search(r"max_volume:\s*(-?(?:\d+(?:\.\d+)?|inf)) dB", audio)
        if not mean or not peak:
            return blocked("AUDIO_MEASUREMENT_FAILED")
        mean_db, peak_db = float(mean.group(1)), float(peak.group(1))
        silent_seconds = sum(float(value) for value in re.findall(r"silence_duration:\s*(\d+(?:\.\d+)?)", audio))
        if mean_db < -40 or peak_db < -30 or silent_seconds >= duration * 0.45:
            return blocked("AUDIO_TOO_QUIET_OR_SILENT", mean_db=mean_db if math.isfinite(mean_db) else None,
                           silent_seconds=silent_seconds)
        if peak_db >= -0.1:
            return blocked("AUDIO_PEAK_TOO_HIGH", peak_db=peak_db)
        return {"status": "TECHNICAL_PASS", "reason": "VIDEO_AND_AUDIO_CHECKED",
                "duration_seconds": duration, "mean_db": mean_db, "peak_db": peak_db,
                "silent_seconds": silent_seconds, "publishable": False,
                "requires": ["rights", "facts", "affiliate_attribution_if_applicable", "advertising_disclosure_if_applicable"]}
    except (OSError, ValueError, KeyError, StopIteration, subprocess.SubprocessError, ZeroDivisionError):
        return blocked("MEDIA_PROBE_OR_DECODE_FAILED")


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("video")
    args = p.parse_args()
    print(json.dumps(inspect(args.video), allow_nan=False))
