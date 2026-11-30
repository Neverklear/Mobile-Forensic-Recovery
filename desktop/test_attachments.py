import hashlib
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from attachments import export_attachment
from adb_bridge import sha256_file


class AttachmentTests(unittest.TestCase):
    def fixture(self,folder):
        source=Path(folder)/"evidence.zip"
        payload=b"synthetic picture\x00\x01" * 100
        part="mms/0/parts/0.bin"
        with ZipFile(source,"w") as z:z.writestr(part,payload)
        return source,part,payload,sha256_file(source),hashlib.sha256(payload).hexdigest()

    def test_verified_attachment_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,part,payload,root,entry=self.fixture(tmp)
            out=Path(tmp)/"exhibit.bin"
            self.assertEqual(export_attachment(src,part,out,root,entry),entry)
            self.assertEqual(out.read_bytes(),payload)
            with self.assertRaises(ValueError):export_attachment(src,part,out,root,entry)

    def test_tampered_archive_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,part,payload,root,entry=self.fixture(tmp)
            src.write_bytes(b"invalid source")
            with self.assertRaisesRegex(ValueError,"Source ZIP changed"):
                export_attachment(src,part,Path(tmp)/"exhibit.bin",root,entry)

    def test_invalid_part_path_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,part,payload,root,entry=self.fixture(tmp)
            with self.assertRaisesRegex(ValueError,"explicit MMS"):
                export_attachment(src,"../private.db",Path(tmp)/"out.bin",root,entry)

    def test_mismatched_part_quarantined(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,part,payload,root,entry=self.fixture(tmp)
            out=Path(tmp)/"exhibit.bin"
            with self.assertRaisesRegex(ValueError,"digest mismatch"):
                export_attachment(src,part,out,root,"0"*64)
            self.assertFalse(out.exists())
            self.assertEqual(len(list(Path(tmp).glob("*.partial-*"))),1)

if __name__=="__main__":unittest.main()
