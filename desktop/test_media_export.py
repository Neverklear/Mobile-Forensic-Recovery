import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from adb_bridge import sha256_file
from media_export import export_media_files


class SeparateMediaExportTests(unittest.TestCase):
    def fixture(self, root):
        mms = {"source":"mms", "thread_id":"42", "timestamp_unit":"seconds",
               "date":"1795552212", "msg_box":"1", "sub":"Family media"}
        parts = [
            {"ct":"image/jpeg", "fn":"../../holiday_photo.jpg", "payload_status":"stream_copied",
             "payload_entry":"mms/0/parts/0.bin"},
            {"ct":"video/mp4", "fn":"video.mp4", "payload_status":"stream_copied",
             "payload_entry":"mms/0/parts/1.bin"},
            {"ct":"image/png", "fn":"unavailable.png", "payload_status":"excluded_by_scope"}
        ]
        raw = {
            "mms/0/message.json":json.dumps(mms).encode(),
            "mms/0/parts/0.json":json.dumps(parts[0]).encode(),
            "mms/0/parts/0.bin":b"\xff\xd8\xff" + b"synthetic-photo",
            "mms/0/parts/1.json":json.dumps(parts[1]).encode(),
            "mms/0/parts/1.bin":b"\x00\x00\x00\x18ftyp" + b"synthetic-movie",
            "mms/0/parts/2.json":json.dumps(parts[2]).encode(),
        }
        manifest = {"format_version":1, "case_reference":"FAMILY", "sms_count":0,
                    "mms_count":1, "part_count":3, "address_count":0,
                    "entry_sha256":{k:hashlib.sha256(v).hexdigest() for k,v in raw.items()}}
        source = root / "evidence.zip"
        with ZipFile(source,"w") as z:
            for name,data in raw.items():
                z.writestr(name,data)
            z.writestr("manifest.json",json.dumps(manifest))
        return source,raw

    def test_pictures_only_individual_files_and_skipped_list(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            original,raw=self.fixture(root)
            initial_sha=sha256_file(original)
            media_folder,count=export_media_files(original,root,"images",initial_sha)
            self.assertEqual(count,1)
            photos=list(media_folder.glob("*.jpg"))
            self.assertEqual(len(photos),1)
            self.assertEqual(photos[0].read_bytes(),raw["mms/0/parts/0.bin"])
            self.assertEqual(len(list(media_folder.glob("*.mp4"))),0)
            self.assertTrue(photos[0].name.startswith(
                datetime.fromtimestamp(1795552212,timezone.utc).strftime("%Y-%m-%d_%H-%M-%S_UTC")))
            self.assertNotIn("holiday_photo",photos[0].name)
            with open(media_folder/"Media_Export_Index.csv",encoding="utf-8-sig",newline="") as f:
                rows=list(csv.DictReader(f))
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]["source_entry"],"mms/0/parts/0.bin")
            self.assertEqual(rows[0]["sha256"],sha256_file(photos[0]))
            skipped=(media_folder/"Skipped_Media.csv").read_text(encoding="utf-8-sig")
            self.assertIn("excluded_by_scope",skipped)
            self.assertEqual(sha256_file(original),initial_sha)
            self.assertIn(sha256_file(photos[0]), (media_folder/"SHA256SUMS.txt").read_text())

    def test_pictures_and_videos_without_recompression(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            original,raw=self.fixture(root)
            folder,count=export_media_files(original,root,"both")
            self.assertEqual(count,2)
            self.assertEqual(next(folder.glob("*.jpg")).read_bytes(),raw["mms/0/parts/0.bin"])
            self.assertEqual(next(folder.glob("*.mp4")).read_bytes(),raw["mms/0/parts/1.bin"])
            self.assertEqual(len(list(folder.glob("*.bin"))),0)
            self.assertNotEqual(folder,export_media_files(original,root,"both")[0])

    def test_wrong_archive_digest_and_empty_photo_set_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            source,_=self.fixture(root)
            with self.assertRaisesRegex(ValueError,"Archive differs"):
                export_media_files(source,root,"images",expected_sha256="0"*64)
            with self.assertRaisesRegex(ValueError,"Choose pictures"):
                export_media_files(source,root,"everything")
            self.assertFalse(any(p.is_dir() and p.name.startswith("MMS_Pictures") for p in root.iterdir()))

    def test_missing_media_is_not_synthesized(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            source,raw=self.fixture(root)
            with ZipFile(source,"r") as z:
                entries={name:z.read(name) for name in z.namelist() if name!="manifest.json"}
            # The single image exists in the manifest but no longer has bytes.
            entries.pop("mms/0/parts/0.bin")
            part=json.loads(entries["mms/0/parts/0.json"])
            part["payload_status"]="excluded_by_scope"
            part.pop("payload_entry")
            entries["mms/0/parts/0.json"]=json.dumps(part).encode()
            manifest={"format_version":1, "sms_count":0, "mms_count":1,
                      "part_count":3, "address_count":0,
                      "entry_sha256":{name:hashlib.sha256(v).hexdigest()
                                      for name,v in entries.items()}}
            new_source=root/"no-image.zip"
            with ZipFile(new_source,"w") as z:
                for name,data in entries.items():z.writestr(name,data)
                z.writestr("manifest.json",json.dumps(manifest))
            with self.assertRaisesRegex(ValueError,"No acquired MMS picture"):
                export_media_files(new_source,root,"images")

if __name__=="__main__":
    unittest.main()
