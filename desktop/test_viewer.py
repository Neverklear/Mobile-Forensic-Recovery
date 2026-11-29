import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from viewer import verify, report

class ArchiveTests(unittest.TestCase):
    def fixture(self, path, tamper=False):
        record=json.dumps({"source":"sms","timestamp_unit":"milliseconds","date":"1700000000000","thread_id":"1","body":"<script>synthetic</script>"}).encode()
        name="sms/0.json"
        manifest={"format_version":1,"entry_sha256":{name:hashlib.sha256(record).hexdigest()},"sms_count":1,"mms_count":0,"part_count":0,"address_count":0}
        with ZipFile(path,"w") as z:
            z.writestr(name,record+(b"x" if tamper else b""))
            z.writestr("manifest.json",json.dumps(manifest))
    def test_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"test.zip";self.fixture(p)
            m,r,h=verify(p)
            self.assertEqual(len(r),1)
            self.assertIn("&lt;script&gt;",report(m,r,h))
    def test_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"test.zip";self.fixture(p,True)
            with self.assertRaises(ValueError):verify(p)

if __name__=="__main__":unittest.main()

