import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from case_package import export_case_package, verify_case_package, human_message_time
from adb_bridge import sha256_file


class CasePackageTests(unittest.TestCase):
    def fixture(self, root):
        sms = {"source": "sms", "thread_id": "21", "timestamp_unit": "milliseconds",
               "date": "1700000000000", "address": "+15550001111",
               "type": "1", "body": "<script>test</script>\nHello\nsecond line"}
        mms = {"source": "mms", "thread_id": "21", "timestamp_unit": "seconds",
               "date": "1700000002", "msg_box": "1", "sub": "Pictures",
               "source_protocol": "mms"}
        part = {"ct": "image/png", "fn": "../../unsafe-name.png", "payload_status": "stream_copied",
                "payload_entry": "mms/0/parts/0.bin"}
        addr = {"address": "+15550001111", "type": "137"}
        media = (b"\x89PNG\r\n\x1a\n" + b"fake-image-binary-data")
        entries = {
            "sms/0.json": json.dumps(sms).encode(),
            "mms/0/message.json": json.dumps(mms).encode(),
            "mms/0/parts/0.json": json.dumps(part).encode(),
            "mms/0/parts/0.bin": media,
            "mms/0/addresses/0.json": json.dumps(addr).encode(),
        }
        manifest = {"format_version": 1, "case_reference": "TEST-101",
                    "manufacturer": "Synthetic", "model": "Pixel",
                    "source_kind": "sms_mms_zip",
                    "entry_sha256": {p: hashlib.sha256(v).hexdigest()
                                     for p, v in entries.items()},
                    "sms_count": 1, "mms_count": 1, "part_count": 1,
                    "address_count": 1, "contact_labels": {"+15550001111": "Test Person"}}
        zip_path = root / "evidence-original.zip"
        with ZipFile(zip_path, "w") as z:
            for p, data in entries.items():
                z.writestr(p, data)
            z.writestr("manifest.json", json.dumps(manifest))
        return zip_path, entries, manifest

    def test_produces_two_readable_reports_and_evidence_folder(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            source, entries, manifest = self.fixture(root)
            digest = sha256_file(source)
            stages = []
            package = export_case_package(source, root, digest, progress=stages.append)
            self.assertTrue(package.is_dir())
            self.assertTrue((package / "Text_Messages.html").is_file())
            self.assertTrue((package / "MMS_and_Pictures.html").is_file())
            evidence = package / "Evidence"
            self.assertEqual(sha256_file(evidence / "Original_Acquisition.zip"), digest)
            txt = (package / "Text_Messages.html").read_text(encoding="utf-8")
            self.assertIn("Test Person", txt)
            self.assertIn("&lt;script&gt;test&lt;/script&gt;", txt)
            self.assertNotIn("<script>test</script>", txt)
            mms = (package / "MMS_and_Pictures.html").read_text(encoding="utf-8")
            self.assertIn("Pictures", mms)
            self.assertIn("Evidence/Media/MMS_0_Part_0.png", mms)
            self.assertNotIn("../../unsafe-name.png</a>", mms)
            media = evidence / "Media" / "MMS_0_Part_0.png"
            self.assertEqual(media.read_bytes(), entries["mms/0/parts/0.bin"])
            metadata = json.loads((evidence / "Media_Metadata.json").read_text(encoding="utf-8"))
            self.assertIsNone(metadata["media"][0]["exif_gps"])
            self.assertEqual(metadata["media"][0]["source_entry"], "mms/0/parts/0.bin")
            self.assertTrue((evidence / "Chain_of_Custody.csv").is_file())
            sums = (evidence / "SHA256SUMS.txt").read_text(encoding="utf-8")
            self.assertIn(digest + "  Evidence/Original_Acquisition.zip", sums)
            self.assertIn("  Text_Messages.html", sums)
            self.assertIn("  MMS_and_Pictures.html", sums)
            self.assertEqual(sha256_file(source), digest)
            self.assertTrue(stages)

    def test_readable_local_and_utc_time_retains_raw_in_evidence(self):
        record={"source":"mms","thread_id":"1","timestamp_unit":"seconds",
                "date":"1795552212"}
        readable=human_message_time(record)
        self.assertIn("2026",readable)
        self.assertIn("UTC",readable)
        self.assertIn("workstation local",readable)
        self.assertNotIn("1795552212",readable)
        self.assertIn("Time unavailable",human_message_time(
            {"timestamp_unit":"unknown","date":"not-a-timestamp"}))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            source,_,_=self.fixture(root)
            package=export_case_package(source,root)
            texts=(package/"Text_Messages.html").read_text(encoding="utf-8")
            mms=(package/"MMS_and_Pictures.html").read_text(encoding="utf-8")
            for report in (texts,mms):
                self.assertNotIn("Raw timestamp:",report)
                self.assertIn("workstation local",report)
                self.assertIn("Source entry",report)
            self.assertIn("1700000000",str((package/"Evidence"/"Original_Acquisition.zip").stat().st_size) if False else
                __import__("zipfile").ZipFile(package/"Evidence"/"Original_Acquisition.zip").read(
                    "mms/0/message.json").decode("utf-8"))

    def test_verify_package_detects_media_modification_or_unlisted_file(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            source, _, _=self.fixture(root)
            package=export_case_package(source,root)
            result=verify_case_package(package)
            self.assertGreaterEqual(result["files_verified"],7)
            media=package/"Evidence"/"Media"/"MMS_0_Part_0.png"
            original_media=media.read_bytes()
            media.write_bytes(b"tampered content")
            with self.assertRaisesRegex(ValueError,"SHA-256 mismatch"):
                verify_case_package(package)
            media.write_bytes(original_media)
            # A newly introduced file isn't in the trusted inventory.
            (package/"extra.txt").write_text("unlisted",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"Unexpected or missing"):
                verify_case_package(package)

    def test_cannot_package_tampered_or_invent_new_source(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            source, _, _=self.fixture(root)
            with self.assertRaisesRegex(ValueError,"Archive differs"):
                export_case_package(source,root,"0"*64)
            self.assertFalse(any(p.name.startswith("Case_TEST-101") for p in root.iterdir()))

    def test_no_attachments_no_location_claim_and_unique_output(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            source, _, _=self.fixture(root)
            first=export_case_package(source,root)
            second=export_case_package(source,root)
            self.assertNotEqual(first,second)
            self.assertIn("Phone location or message origin was not independently acquired",
                (first/"Evidence"/"Media_Metadata.json").read_text(encoding="utf-8"))
            self.assertEqual((first/"Evidence"/"Original_Acquisition.zip").read_bytes(),
                             (second/"Evidence"/"Original_Acquisition.zip").read_bytes())

if __name__ == "__main__":
    unittest.main()
