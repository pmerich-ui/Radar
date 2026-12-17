"""Blender VSE renders original composed scenes without external assets."""
import bpy, json, sys
job=json.loads(sys.argv[sys.argv.index("--")+1])
scene=bpy.context.scene
editor=scene.sequence_editor_create()
strips=editor.strips if hasattr(editor,"strips") else editor.sequences
start=1
for i,(path,duration) in enumerate(zip(job["frames"],job["durations"])):
    strip=strips.new_image(f"Scene {i}",path,1,start)
    strip.frame_final_duration=duration*job["fps"]
    start+=duration*job["fps"]
scene.frame_start=1;scene.frame_end=start-1
r=scene.render
r.resolution_x=1080;r.resolution_y=1920;r.resolution_percentage=100;r.fps=job["fps"]
r.use_sequencer=True
scene.view_settings.view_transform="Standard"
r.image_settings.file_format="FFMPEG";r.ffmpeg.format="MPEG4";r.ffmpeg.codec="H264"
r.ffmpeg.constant_rate_factor="HIGH";r.ffmpeg.audio_codec="NONE"
r.filepath=job["out"];r.use_file_extension=False
bpy.ops.render.render(animation=True)
