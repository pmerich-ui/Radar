import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.video_qa_agent import inspect


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class MediaQA(unittest.TestCase):
    def test_real_media(self):
        with tempfile.TemporaryDirectory() as temp:
            for name, audio, expected in [
                ("audible", "sine=frequency=440:sample_rate=44100", "TECHNICAL_PASS"),
                ("silent", "anullsrc=r=44100:cl=mono", "BLOCKED"),
                ("missing", None, "BLOCKED"),
            ]:
                with self.subTest(name=name):
                    file = Path(temp) / (name + ".mp4")
                    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                           "color=c=blue:s=1080x1920:r=24"]
                    if audio:
                        cmd += ["-f", "lavfi", "-i", audio, "-c:a", "aac"]
                    cmd += ["-t", "15", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt",
                            "yuv420p", "-threads", "2", str(file)]
                    subprocess.run(cmd, check=True, timeout=120)
                    result = inspect(file)
                    self.assertEqual(result["status"], expected, result)
                    self.assertFalse(result["publishable"])
                    if name == "audible":
                        self.assertNotIn("owner_approval", result["requires"])
                        self.assertNotIn("visual_review", result["requires"])
                        self.assertIn("rights", result["requires"])

    def test_missing_file(self):
        self.assertEqual(inspect("/not-a-real-file.mp4")["status"], "BLOCKED")
