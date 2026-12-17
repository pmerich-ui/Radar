import json
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from src import video_provider_pool as pool
from src.video_provider_router import registry, fallback

class PoolTests(unittest.TestCase):
    def test_all_20_probed_and_external_fail_closed(self):
        with patch.object(pool,"_moviepy_ready",return_value=True), patch.object(pool,"_remotion_cli",return_value=None):
            rows=pool.probe_all()
        self.assertEqual(len(rows),20)
        self.assertEqual(len({x["provider"] for x in rows}),20)
        self.assertTrue(next(x for x in rows if x["provider"]=="moviepy")["ready"])
        self.assertTrue(all(not x["ready"] for x in rows if x["mode"]!="local"))

    def test_fallback_through_unavailable_and_failed_providers(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); target=root/"out.mp4"
            rows=[{"provider":"remotion","ready":False},{"provider":"moviepy","ready":True},
                  {"provider":"blender","ready":True},{"provider":"kdenlive","ready":True}]
            tried=[]
            def fail(*args):
                tried.append("moviepy")
                raise RuntimeError("fixture failure")
            def fail2(*args):
                tried.append("blender")
                raise ValueError("fixture failure")
            def success(frames,durations,fps,path):
                tried.append("kdenlive");path.write_bytes(b"synthetic visual")
            def mux(visual,audio,voice,duration,fps,path):path.write_bytes(b"synthetic result")
            with patch.object(pool,"_mux",side_effect=mux):
                r=pool.route([root/"a"],(15,),root/"a.wav",None,24,target,
                             lambda:self.fail("fallback should not be called"),probes=rows,
                             adapters={"moviepy":fail,"blender":fail2,"kdenlive":success},
                             qa=lambda p:{"status":"TECHNICAL_PASS"})
            self.assertEqual(tried,["moviepy","blender","kdenlive"])
            self.assertEqual(r["provider"],"kdenlive")
            self.assertEqual(len(r["attempts"]),3)
            self.assertTrue(target.exists())

    def test_failed_local_qa_uses_original(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);target=root/"out.mp4"
            def adapter(frames,durations,fps,path):path.write_bytes(b"bad")
            def mux(visual,audio,voice,duration,fps,path):path.write_bytes(b"bad")
            def original():target.write_bytes(b"good")
            def qa(path):return {"status":"TECHNICAL_PASS" if path.read_bytes()==b"good" else "BLOCKED"}
            with patch.object(pool,"_mux",side_effect=mux):
                r=pool.route([root/"a"],(15,),root/"a.wav",None,24,target,original,
                             probes=[{"provider":"moviepy","ready":True}],adapters={"moviepy":adapter},qa=qa)
            self.assertEqual(r["provider"],"local_ffmpeg")

    def test_external_return_requires_matching_job_hash_and_zero_cost(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); video=root/"video.mp4";video.write_bytes(b"fixture")
            request={"provider":"invideo","status":"PRIVATE_HANDOFF_ONLY","max_cost_chf":0}
            request["job_id"]=hashlib.sha256(json.dumps(request,sort_keys=True).encode()).hexdigest()
            (root/"request.json").write_text(json.dumps(request))
            receipt=root/"receipt.json"
            proof={"provider":"invideo","job_id":request["job_id"],
                   "sha256":hashlib.sha256(video.read_bytes()).hexdigest(),"cost_chf":0,"charged":False}
            for key in ("cost_evidence","rights_evidence","product_facts_evidence","disclosure_evidence"):
                proof[key]="synthetic evidence for unit test"
            with patch.object(pool,"inspect",return_value={"status":"TECHNICAL_PASS"}):
                receipt.write_text(json.dumps(proof))
                result=pool.accept_handoff(root,video,receipt)
                self.assertFalse(result["publication_authorized"])
                for changed in ({"cost_chf":1},{"charged":None},{"sha256":"wrong"},{"rights_evidence":""}):
                    receipt.write_text(json.dumps({**proof,**changed}))
                    with self.assertRaises(ValueError):pool.accept_handoff(root,video,receipt)

    def test_confirmed_no_credit_fallback_and_unknown_charge_stop(self):
        rows=registry(json.dumps([dict(name=x,enabled=True,commercial_rights=True,supports_vertical=True,
                                       credits=0,cost_credits=0,priority=i) for i,x in enumerate(("first","next"))]))
        calls=[]
        def attempt(p):
            calls.append(p.name)
            return {"status":"INSUFFICIENT_CREDITS","charged":False} if p.name=="first" else {"status":"SUCCEEDED","verified_file":"fixture.mp4","charged":False}
        self.assertEqual(fallback(rows,attempt)["provider"],"next")
        self.assertEqual(calls,["first","next"])
        self.assertEqual(len(fallback(rows,lambda p:{"status":"FAILED"})["attempts"]),1)

if __name__=="__main__":unittest.main()
