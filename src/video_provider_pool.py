"""CHF-0 production pool. All 20 providers are inventoried on every render.
Only executable, cost-free local adapters are invoked automatically.
External providers are explicit private handoffs, never implicit paid API calls.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from .video_qa_agent import inspect

# Provider order within each capability class is deterministic.
PROVIDERS = (
    ("remotion", "local", "Remotion CLI + eligible commercial licence"),
    ("moviepy", "local", "MoviePy 2 dedicated Python environment"),
    ("blender", "local", "Blender VSE"),
    ("kdenlive", "local", "Kdenlive-compatible MLT rendering engine"),
    ("comfyui_wan", "gpu_handoff", "ComfyUI + Wan model and verified GPU/licence"),
    ("ltx_video", "gpu_handoff", "LTX model and verified GPU/licence"),
    ("creative_claw", "connector_handoff", "Creative Claw connector"),
    ("invideo", "connector_handoff", "invideo connector"),
    ("visla", "connector_handoff", "Visla connector"),
    ("veed", "connector_handoff", "VEED connector"),
    ("higgsfield", "connector_handoff", "Higgsfield connector"),
    ("fal", "connector_handoff", "fal connector"),
    ("canva", "connector_handoff", "Canva connector"),
    ("adobe_express", "connector_handoff", "Adobe connector"),
    ("capcut", "editor_handoff", "CapCut editor"),
    ("clipchamp", "editor_handoff", "Clipchamp editor"),
    ("davinci_resolve", "editor_handoff", "DaVinci Resolve editor"),
    ("runway", "api_handoff", "Runway account/API"),
    ("shotstack", "api_handoff", "Shotstack account/API"),
    ("creatomate", "api_handoff", "Creatomate account/API"),
)
ROOT = Path(__file__).resolve().parents[1]

def _moviepy_python():
    return os.environ.get("DEALRADAR_MOVIEPY_PYTHON") or sys.executable

def _remotion_cli():
    path = Path(os.environ.get("DEALRADAR_REMOTION_DIR", ROOT / "video" / "remotion"))
    cli = path / "node_modules" / ".bin" / "remotion"
    return cli if cli.is_file() and os.access(cli, os.X_OK) else None

def _moviepy_ready():
    try:
        check = subprocess.run([_moviepy_python(), "-c",
            "from moviepy import ImageClip, concatenate_videoclips"],
            timeout=12, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return check.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False

def probe_all():
    """Probe every entry without submitting jobs, purchasing credits or uploading assets."""
    remotion = _remotion_cli()
    local = {
        "remotion": bool(remotion and os.environ.get("DEALRADAR_REMOTION_LICENSE_CONFIRMED") == "1"),
        "moviepy": _moviepy_ready(),
        "blender": bool(shutil.which("blender")),
        "kdenlive": bool(shutil.which("melt")),
    }
    result = []
    for name, mode, requirement in PROVIDERS:
        if mode == "local":
            ready = local[name]
            status = "LOCAL_READY" if ready else "LOCAL_RUNTIME_OR_LICENSE_MISSING"
        else:
            ready = False
            status = "HANDOFF_ONLY_NO_LIVE_QUOTA_VERIFICATION"
        result.append(dict(provider=name, mode=mode, ready=ready, status=status,
                           requirement=requirement, charge_authorized=False))
    return result

def _run(cmd, timeout=180):
    subprocess.run([str(x) for x in cmd], check=True, timeout=timeout,
                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

def _digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def _moviepy(frames, durations, fps, path):
    _run([_moviepy_python(), str(Path(__file__).with_name("moviepy_scene_worker.py")),
          json.dumps({"frames":list(map(str,frames)), "durations":durations,"fps":fps,"out":str(path)})])

def _blender(frames, durations, fps, path):
    _run(["blender", "-b", "-t", "2", "--factory-startup", "--python",
          str(Path(__file__).with_name("blender_scene_worker.py")), "--",
          json.dumps({"frames":list(map(str,frames)), "durations":durations,"fps":fps,"out":str(path)})],
         timeout=240)

def _kdenlive(frames, durations, fps, path):
    # MLT is the actual Kdenlive render engine. Explicit profile supports vertical output.
    # A private XML project preserves exact per-scene timing and no external media URLs.
    import xml.etree.ElementTree as ET
    root=ET.Element("mlt",producer="sequence")
    ET.SubElement(root,"profile",description="DealRadar vertical",width="1080",height="1920",
                  frame_rate_num=str(fps),frame_rate_den="1",progressive="1",
                  sample_aspect_num="1",sample_aspect_den="1",
                  display_aspect_num="9",display_aspect_den="16",colorspace="709")
    for i,p in enumerate(frames):
        producer=ET.SubElement(root,"producer",id=f"scene{i}")
        for n,v in (("resource",str(p)),("mlt_service","qimage"),("length",str(fps*durations[i]))):
            ET.SubElement(producer,"property",name=n).text=v
    playlist=ET.SubElement(root,"playlist",id="sequence")
    for i,sec in enumerate(durations):
        ET.SubElement(playlist,"entry",producer=f"scene{i}",**{"in":"0","out":str(sec*fps-1)})
    xml=path.with_suffix(".mlt")
    ET.ElementTree(root).write(xml,encoding="utf-8",xml_declaration=True)
    _run(["melt",str(xml),"-consumer","avformat:"+str(path),"vcodec=libx264",
          "acodec=aac","an=1","pix_fmt=yuv420p","preset=fast","crf=19","threads=2","real_time=-2",
          "width=1080","height=1920",f"r={fps}"])

def _remotion(frames, durations, fps, path):
    cli=_remotion_cli()
    if cli is None or os.environ.get("DEALRADAR_REMOTION_LICENSE_CONFIRMED")!="1":
        raise RuntimeError("REMOTION_NOT_AUTHORIZED")
    # Copy only the known, precomposed frames to a per-job private publicDir.
    assets=path.parent/"remotion-assets";assets.mkdir()
    for i,p in enumerate(frames):shutil.copyfile(p,assets/f"scene-{i}.png")
    props=path.parent/"remotion-props.json"
    props.write_text(json.dumps({"durations":durations,"fps":fps}),encoding="utf-8")
    project=cli.parents[2]
    # The project and its pinned dependencies must be provisioned in the runtime.
    options=[cli, "render", project/"index.jsx", "DealRadar", path,
             "--props", props, "--public-dir",assets, "--fps",fps,
             "--duration",sum(durations)*fps,"--codec","h264","--crf",19,
             "--concurrency",2]
    browser=shutil.which("chromium") or shutil.which("google-chrome")
    if browser:options.extend(["--browser-executable",browser])
    _run(options,timeout=240)

ADAPTERS={"remotion":_remotion,"moviepy":_moviepy,"blender":_blender,"kdenlive":_kdenlive}

def _mux(visual, audio, voice, duration, fps, target):
    args=["ffmpeg","-nostdin","-v","error","-y","-i",visual,"-stream_loop","-1","-i",audio]
    if voice:
        args += ["-i",voice,"-filter_complex",
                 "[1:a]volume=0.16[m];[2:a]highpass=f=80,acompressor=threshold=0.125:ratio=3,apad[v];[m][v]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.85[a]",
                 "-map","0:v:0","-map","[a]"]
    else:
        args += ["-map","0:v:0","-map","1:a:0"]
    args += ["-t",duration,"-vf","scale=1080:1920,setsar=1","-r",fps,
             "-c:v","libx264","-preset","fast","-crf",19,"-pix_fmt","yuv420p",
             "-c:a","aac","-movflags","+faststart","-threads",2,target]
    _run(args)

def route(frames, durations, audio, voice, fps, target, fallback, *, probes=None, adapters=None, qa=inspect):
    """Probe all, then run each ready local adapter once until valid.
    All attempts are local; no publisher or external credits may be used.
    Unknown remote operations are never submitted. Final FFmpeg path is preserved.
    """
    statuses=probe_all() if probes is None else probes
    engines=ADAPTERS if adapters is None else adapters
    attempts=[]
    target=Path(target).resolve()
    frames=[Path(p).resolve() for p in frames]
    audio=Path(audio).resolve()
    voice=Path(voice).resolve() if voice else None
    if not (len(frames)==len(durations) and 15<=sum(durations)<=20 and fps in (24,30)
            and all(type(d) is int and d>0 for d in durations)):
        raise ValueError("INVALID_VIDEO_TIMELINE")
    # Local rendering may proceed only for explicit adapter keys with a true readiness check.
    for row in statuses:
        name=row["provider"]
        if row.get("ready") is not True or name not in engines:
            continue
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            visual=Path(tmp)/"silent.mp4"
            final=Path(tmp)/"checked.mp4"
            try:
                engines[name](frames,durations,fps,visual)
                _mux(visual,audio,voice,sum(durations),fps,final)
                if qa(final).get("status")!="TECHNICAL_PASS":
                    raise ValueError("MEDIA_QA_FAILED")
                os.replace(final,target)
                attempts.append({"provider":name,"status":"TECHNICAL_PASS","charged":False})
                print("VIDEO_PROVIDER_ROUTE="+json.dumps({"provider":name,"attempts":attempts}),file=sys.stderr)
                return {"provider":name,"attempts":attempts,"checks":statuses}
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                # Local isolated job: no charge, no external submission, no publication.
                attempts.append({"provider":name,"status":"LOCAL_FAILED","error":type(exc).__name__,"charged":False})
    fallback()
    passed=qa(target).get("status")=="TECHNICAL_PASS"
    attempts.append({"provider":"local_ffmpeg","status":"TECHNICAL_PASS" if passed else "MEDIA_QA_FAILED","charged":False})
    print("VIDEO_PROVIDER_ROUTE="+json.dumps({"provider":"local_ffmpeg","attempts":attempts}),file=sys.stderr)
    return {"provider":"local_ffmpeg","attempts":attempts,"checks":statuses}

def prepare_handoff(provider, manifest, destination):
    """Create a private, exact-offer production package for ANY listed provider.
    Never uploads, pays, publishes or bypasses product evidence. External clips
    remain drafts and must pass the existing evidence-validation route.
    """
    known={p[0]:p for p in PROVIDERS}
    if provider not in known:raise ValueError("UNKNOWN_PROVIDER")
    from .product_campaign import validate, image_ad
    manifest=Path(manifest).resolve()
    brief=json.loads(manifest.read_text(encoding="utf-8"))
    photo,audio,price=validate(brief,manifest.parent)
    if audio is None:raise ValueError("AUDIO_EVIDENCE_MISSING")
    # Avoid putting private work into a Git checkout or publicly served directory.
    destination=Path(destination).resolve()
    if any((p/".git").exists() for p in (destination,*destination.parents)):
        raise ValueError("PRIVATE_HANDOFF_REQUIRED")
    destination.mkdir(mode=0o700,parents=True,exist_ok=False)
    scenes=[]
    for i,scene in enumerate(("hook","detail","offer","cta")):
        path=destination/f"scene-{i}.png"
        image_ad(brief,photo,price,path,scene=scene)
        scenes.append({"file":path.name,"sha256":_digest(path),"duration":(3,4,5,3)[i]})
    soundtrack=destination/("audio"+audio.suffix.lower())
    shutil.copyfile(audio,soundtrack)
    request={"provider":provider,"status":"PRIVATE_HANDOFF_ONLY","max_cost_chf":0,
             "width":1080,"height":1920,"duration_seconds":15,"fps":24,
             "scenes":scenes,"audio":{"file":soundtrack.name,"sha256":_digest(soundtrack)},
             "instructions":"Use exact supplied product artwork, price and disclosure; no new product features, faces, logos or altered product. Animate/cut only; retain audible cleared audio. Return MP4 draft with cost and rights evidence.",
             "publication_authorized":False}
    request["job_id"]=hashlib.sha256(json.dumps(request,sort_keys=True).encode()).hexdigest()
    (destination/"request.json").write_text(json.dumps(request,indent=2),encoding="utf-8")
    return {"provider":provider,"status":request["status"],"job_id":request["job_id"],"publication_authorized":False}

def accept_handoff(package, video, receipt):
    """Match a returned external draft to its private job and exact bytes.
    Assertions need independently obtained evidence; this never authorizes publication.
    """
    package=Path(package).resolve();video=Path(video).resolve()
    request=json.loads((package/"request.json").read_text(encoding="utf-8"))
    proof=json.loads(Path(receipt).read_text(encoding="utf-8"))
    if request.get("status")!="PRIVATE_HANDOFF_ONLY" or request.get("max_cost_chf")!=0:
        raise ValueError("INVALID_HANDOFF_REQUEST")
    job_id=request.get("job_id")
    unhashed=dict(request);unhashed.pop("job_id",None)
    if job_id!=hashlib.sha256(json.dumps(unhashed,sort_keys=True).encode()).hexdigest():
        raise ValueError("HANDOFF_REQUEST_HASH_MISMATCH")
    if (proof.get("job_id")!=job_id or proof.get("provider")!=request["provider"]
            or proof.get("sha256")!=_digest(video) or type(proof.get("cost_chf")) not in (int,float)
            or proof["cost_chf"]!=0 or proof.get("charged") is not False):
        raise ValueError("HANDOFF_COST_OR_HASH_UNVERIFIED")
    for key in ("cost_evidence","rights_evidence","product_facts_evidence","disclosure_evidence"):
        if not isinstance(proof.get(key),str) or not proof[key].strip():
            raise ValueError("MISSING_"+key.upper())
    qa=inspect(video)
    if qa.get("status")!="TECHNICAL_PASS":
        raise ValueError("HANDOFF_TECHNICAL_QA_FAILED")
    return {"provider":request["provider"],"job_id":job_id,"sha256":proof["sha256"],
            "status":"EXTERNAL_DRAFT_TECHNICAL_PASS","publication_authorized":False,
            "technical_qa":qa}

def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("status")
    x=sub.add_parser("prepare");x.add_argument("provider",choices=[p[0] for p in PROVIDERS]);x.add_argument("manifest");x.add_argument("destination")
    y=sub.add_parser("accept");y.add_argument("package");y.add_argument("video");y.add_argument("receipt")
    a=p.parse_args()
    if a.command=="status":result=probe_all()
    elif a.command=="prepare":result=prepare_handoff(a.provider,a.manifest,a.destination)
    else:result=accept_handoff(a.package,a.video,a.receipt)
    print(json.dumps(result,indent=2))

if __name__=="__main__":main()
