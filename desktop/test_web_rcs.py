"""No browser login or personal messages required for these tests."""
import json
import tempfile
import unittest
from pathlib import Path
from web_rcs import browser_profile,safe_scope,make_interchange,store_interchange

def fixture():
    return {
        "conversation_label":"Synthetic Test",
        "conversation_id":"web-abc",
        "coverage":{"transport_verified":False,"complete_history_verified":False,
                    "media_bytes_captured":False,
                    "rendered_initial":1,"rendered_final":2,
                    "in_requested_range":1,"stop_reason":"date_boundary_reached"},
        "undated_observations":[{"local_position":0,"text":"No timestamp"}],
        "records":[{"message_id":"synthetic1","conversation_id":"web-abc",
             "timestamp_utc":"2026-11-30T15:00:00.000Z",
             "sender":"Test","participants":["Test"],
             "direction":"incoming","event":"message","text":"Synthetic <chat>",
             "attachments":[]}]
    }
class WebCaptureTests(unittest.TestCase):
    def test_case_profile_is_isolated(self):
        with tempfile.TemporaryDirectory() as d:
            profile=browser_profile("LAB-001",d)
            self.assertIn("LAB-001",str(profile))
            with self.assertRaises(ValueError):browser_profile("../escape",d)
    def test_exact_scope_required(self):
        self.assertEqual(safe_scope({"since_ms":100,"until_ms":200}),
                         {"since_ms":100,"until_ms":200,"max_clicks":80})
        with self.assertRaises(ValueError):safe_scope({"since_ms":200,"until_ms":100})
        with self.assertRaises(ValueError):safe_scope({"max_clicks":300})
    def test_strict_external_provenance(self):
        exported=make_interchange(fixture(),"LAB-002")
        self.assertEqual(exported["schema"],"neverklear.rcs.interchange.v1")
        self.assertEqual(exported["provenance"]["transport"],"unknown: web displays RCS, SMS and MMS")
        with self.assertRaises(ValueError):
            obj=fixture()
            obj["coverage"]["transport_verified"]=True
            make_interchange(obj,"LAB-002")
    def test_writes_immutable_json_with_sha_and_imports(self):
        with tempfile.TemporaryDirectory() as d:
            path,manifest,records,digest,coverage=store_interchange(fixture(),d,"LAB-003")
            self.assertEqual(len(digest),64)
            self.assertEqual(len(records),1)
            self.assertIn("NOT verified",manifest["limitations"])
            self.assertEqual(coverage["stop_reason"],"date_boundary_reached")
            self.assertIn("<chat>",path.read_text(encoding="utf-8"))
            import hashlib
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),digest)
    def test_no_false_complete_report(self):
        f=fixture();f["records"]=[]
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError,"No dated"):
                store_interchange(f,d,"LAB-004")
if __name__=="__main__":unittest.main()
