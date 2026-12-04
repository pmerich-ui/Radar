"""Offline V10 prototype. No network, publishing or paid calls."""
import sqlite3, subprocess, json, pathlib, sys
def connect(path):
    db=sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS v10_jobs(id TEXT PRIMARY KEY, status TEXT NOT NULL DEFAULT 'pending')")
    db.commit()
    return db
def claim(db, job):
    with db:
        return db.execute("UPDATE v10_jobs SET status='running' WHERE id=? AND status='pending'",(job,)).rowcount==1
def render(out):
    out=pathlib.Path(out); out.mkdir(parents=True,exist_ok=True)
    image=out/'test.png'; video=out/'test.mp4'
    subprocess.run(['ffmpeg','-y','-f','lavfi','-i','color=c=0x17354a:s=1080x1920','-frames:v','1','-threads','1',str(image)],check=True,capture_output=True)
    subprocess.run(['ffmpeg','-y','-loop','1','-framerate','25','-i',str(image),'-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-t','15','-c:v','libx264','-threads','2','-pix_fmt','yuv420p','-c:a','aac',str(video)],check=True,capture_output=True)
    return video
def qa(video):
    p=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(video)]))
    v=next(s for s in p['streams'] if s['codec_type']=='video')
    a=next(s for s in p['streams'] if s['codec_type']=='audio')
    assert (v['width'],v['height'])==(1080,1920) and 15<=float(p['format']['duration'])<=20
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(video),'-f','null','-'],check=True,capture_output=True)
    return {'technical_pass':True,'creative_pass':False,'publish_allowed':False,'audio_codec':a['codec_name']}
if __name__=='__main__':
    print(json.dumps(qa(render(sys.argv[1]))))
