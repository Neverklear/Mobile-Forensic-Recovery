import hashlib, json, tempfile, unittest
from pathlib import Path
from rcs_import import import_rcs

def fixture():
    return {"schema":"neverklear.rcs.interchange.v1",
       "provenance":{"method":"authorized_manual_export","source_tool":"Synthetic provider",
                     "source_description":"Synthetic user-approved fixture",
                     "acquired_utc":"2026-11-30T16:00:00Z"},
       "messages":[{"message_id":"m-01","conversation_id":"c-1",
         "timestamp_utc":"2026-11-30T16:01:00Z","sender":"+15550001111",
         "participants":["+15550002222"],"direction":"incoming",
         "event":"message","text":"<synthetic>",
         "attachments":[{"filename":"a.png","mime_type":"image/png","sha256":"0"*64}]}]}

class RcsImportTests(unittest.TestCase):
    def check_bad(self,fn,needle):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"data.json";obj=fixture();fn(obj)
            p.write_text(json.dumps(obj),encoding="utf-8")
            with self.assertRaisesRegex(ValueError,needle):import_rcs(p)
    def test_source_digest(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"data.json";p.write_text(json.dumps(fixture()),encoding="utf-8")
            digest=hashlib.sha256(p.read_bytes()).hexdigest()
            meta,rows,h=import_rcs(p,digest)
            self.assertEqual(h,digest)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]["thread_id"],"rcs:c-1")
            self.assertEqual(meta["source_kind"],"external_rcs_interchange")
            self.assertIn("NOT verified",meta["limitations"])
            with self.assertRaisesRegex(ValueError,"SHA-256"):
                import_rcs(p,"f"*64)
    def test_provenance_rejected(self):
        self.check_bad(lambda d:d["provenance"].update(method="private_db"),"provenance")
    def test_timestamp_rejected(self):
        self.check_bad(lambda d:d["messages"][0].update(timestamp_utc="2026-11-30"),"UTC")
    def test_attachment_path_rejected(self):
        self.check_bad(lambda d:d["messages"][0]["attachments"][0].update(filename="../a"),"basename")
    def test_duplicate_json_key(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.json";p.write_text('{"schema":"one","schema":"two"}')
            with self.assertRaisesRegex(ValueError,"Duplicate JSON"):import_rcs(p)
if __name__=="__main__":unittest.main()
