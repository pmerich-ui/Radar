"""Isolated MoviePy 2 adapter; keeps separate Pillow dependency from main runtime."""
import json
import sys
from moviepy import ImageClip, concatenate_videoclips

def main():
    job=json.loads(sys.argv[1])
    clips=[ImageClip(p).with_duration(d) for p,d in zip(job["frames"],job["durations"])]
    video=concatenate_videoclips(clips,method="chain")
    try:
        video.write_videofile(job["out"],fps=job["fps"],codec="libx264",audio=False,
                              preset="fast",threads=2,ffmpeg_params=["-crf","19","-pix_fmt","yuv420p"],logger=None)
    finally:
        video.close()
        for c in clips:c.close()

if __name__=="__main__":main()
