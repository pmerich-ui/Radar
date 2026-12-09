import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from src.buffer_delivery import deliver

CHANNEL = "channel-fixture"


class BufferDeliveryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.video = self.root / "fixture.mp4"
        self.video.write_bytes(b"fixture")
        self.receipt = self.root / "receipt.json"
        self.evidence = {"sha256":hashlib.sha256(b"fixture").hexdigest(),"channel_id":CHANNEL,
                         "rights_verified":True,"facts_verified":True,"publication_authorized":True,
                         "caption":"Fixture only","affiliate_ad":False}
        self.calls = []
        self.addCleanup(patch.stopall)
        patch("src.buffer_delivery.ORG", "org-fixture").start()
        patch("src.buffer_delivery.CHANNEL", CHANNEL).start()

    def run_delivery(self, call=None):
        self.receipt.write_text(json.dumps(self.evidence))
        return deliver(self.video,self.receipt,self.root/"state.sqlite",token="fixture",qa=lambda p:{"status":"TECHNICAL_PASS"},call=call or self.mock)

    def mock(self,url,token,body,headers):
        self.calls.append(url)
        if "uploads.buffer.com" in url:
            self.assertEqual(body,b"fixture")
            return {"id":"asset-fixture","type":"video","mimeType":"video/mp4","status":"ready"}
        self.assertIn(CHANNEL,json.loads(body)["query"])
        return {"data":{"createPost":{"post":{"id":"post-fixture","dueAt":"2026-12-07T09:00:00Z"}}}}

    def test_schedule_once(self):
        self.assertEqual(self.run_delivery()["status"],"SCHEDULED")
        self.assertTrue(self.run_delivery()["duplicate_prevented"])
        self.assertEqual(len(self.calls),2)

    def test_creative_score_not_required_but_security_gates_remain(self):
        self.evidence["creative_score"] = 0
        self.evidence["independent_creative_review"] = False
        self.assertEqual(self.run_delivery()["status"], "SCHEDULED")
        self.assertEqual(len(self.calls), 2)

    def test_affiliate_facts_required(self):
        self.evidence["affiliate_ad"] = True
        with self.assertRaisesRegex(ValueError, "AFFILIATE_EVIDENCE_REQUIRED"):
            self.run_delivery()
        self.assertFalse(self.calls)

    def test_missing_rights_blocks(self):
        self.evidence["rights_verified"] = False
        with self.assertRaisesRegex(ValueError,"PUBLICATION_EVIDENCE_REQUIRED"):
            self.run_delivery()
        self.assertFalse(self.calls)

    def test_uncertain_schedule_never_repeated(self):
        def broken(url,token,body,headers):
            if "uploads.buffer.com" in url:
                return self.mock(url,token,body,headers)
            self.calls.append(url)
            raise TimeoutError()
        with self.assertRaises(TimeoutError):
            self.run_delivery(broken)
        r = self.run_delivery()
        self.assertEqual(r["status"],"POST_REQUESTED")
        self.assertEqual(len(self.calls),2)
