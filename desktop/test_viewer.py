import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from viewer import verify, report, filter_records, direction, timestamp

class ArchiveTests(unittest.TestCase):
    def fixture(self, path, tamper=False):
        record=json.dumps({"source":"sms","timestamp_unit":"milliseconds","date":"1700000000000","thread_id":"1","body":"<script>synthetic</script>"}).encode()
        name="sms/0.json"
        manifest={"format_version":1,"entry_sha256":{name:hashlib.sha256(record).hexdigest()},"sms_count":1,"mms_count":0,"part_count":0,"address_count":0}
        with ZipFile(path,"w") as z:
            z.writestr(name,record+(b"x" if tamper else b""))
            z.writestr("manifest.json",json.dumps(manifest))
    def test_streaming_report_does_not_overwrite(self):
        from viewer import write_report_file
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/"source.zip";self.fixture(source)
            m,r,digest=verify(source)
            output=Path(tmp)/"report.html"
            result_hash=write_report_file(output,m,r,digest,source_path=source)
            self.assertEqual(hashlib.sha256(output.read_bytes()).hexdigest(),result_hash)
            self.assertIn("&lt;script&gt;",output.read_text(encoding="utf-8"))
            with self.assertRaises(FileExistsError):
                write_report_file(output,m,r,digest,source_path=source)
            source.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError,"Source ZIP changed"):
                write_report_file(Path(tmp)/"second.html",m,r,digest,source_path=source)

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

    def test_external_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"test.zip";self.fixture(p)
            correct=hashlib.sha256(p.read_bytes()).hexdigest()
            self.assertEqual(verify(p,correct)[2],correct)
            with self.assertRaises(ValueError):verify(p,"0"*64)
    def test_filters_and_timestamp(self):
        r={"_entry":"sms/0.json","thread_id":"7","type":"1","body":"Synthetic Message","timestamp_unit":"milliseconds","date":"1700000000000"}
        self.assertEqual(filter_records([r],"MESSAGE","7"),[r])
        self.assertEqual(filter_records([r],"MESSAGE","8"),[])
        self.assertEqual(direction(r),"Incoming")
        self.assertEqual(timestamp(r),"2023-11-14T22:13:20+00:00")
    def test_source_type_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"wrong.zip"
            data=b'{"source":"mms","date":"1700000000000","timestamp_unit":"milliseconds"}'
            name="sms/0.json"
            manifest={"format_version":1,"entry_sha256":{name:hashlib.sha256(data).hexdigest()},
                      "sms_count":1,"mms_count":0,"part_count":0,"address_count":0}
            with ZipFile(p,"w") as z:
                z.writestr(name,data);z.writestr("manifest.json",json.dumps(manifest))
            with self.assertRaisesRegex(ValueError,"source/type"):verify(p)
    def test_zip_expansion_limit(self):
        from zipfile import ZIP_DEFLATED
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"bomb.zip"
            with ZipFile(p,"w",compression=ZIP_DEFLATED) as z:
                z.writestr("sms/0.json",b"x"*2_000_000)
                z.writestr("manifest.json",'{}')
            with self.assertRaisesRegex(ValueError,"decompression bomb"):verify(p)
    def test_orphan_attachment(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"test.zip"
            name="mms/0/parts/0.bin";data=b"synthetic"
            m={"format_version":1,"entry_sha256":{name:hashlib.sha256(data).hexdigest()},"sms_count":0,"mms_count":0,"part_count":0,"address_count":0}
            with ZipFile(p,"w") as z:
                z.writestr(name,data);z.writestr("manifest.json",json.dumps(m))
            with self.assertRaises(ValueError):verify(p)
    def test_mms_attachment_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"test.zip"
            rows={"mms/0/message.json":json.dumps({"source":"mms","timestamp_unit":"seconds","date":"1700000000"}).encode(),
                  "mms/0/parts/0.json":json.dumps({"payload_status":"stream_copied","payload_entry":"mms/0/parts/0.bin"}).encode(),
                  "mms/0/parts/0.bin":b"synthetic"}
            m={"format_version":1,"entry_sha256":{k:hashlib.sha256(x).hexdigest() for k,x in rows.items()},"sms_count":0,"mms_count":1,"part_count":1,"address_count":0}
            with ZipFile(p,"w") as z:
                for k,x in rows.items():z.writestr(k,x)
                z.writestr("manifest.json",json.dumps(m))
            self.assertEqual(len(verify(p)[1]),1)

    def test_unknown_timestamp_units(self):
        self.assertEqual(timestamp({"date":"1700000000","timestamp_unit":"unexpected"}),"Unknown")
    def test_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"bad.zip"
            with ZipFile(p,"w") as z:
                z.writestr("manifest.json",'{"format_version":1,"format_version":1}')
            with self.assertRaisesRegex(ValueError,"Duplicate JSON key"):verify(p)
    def test_boolean_manifest_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"bad.zip"
            with ZipFile(p,"w") as z:
                z.writestr("manifest.json",json.dumps({"format_version":1,"entry_sha256":{},"sms_count":False,"mms_count":0,"part_count":0,"address_count":0}))
            with self.assertRaisesRegex(ValueError,"Invalid manifest count"):verify(p)
    def test_report_scope_and_attachment(self):
        r={"_entry":"mms/0/message.json","timestamp_unit":"seconds","date":"1700000000","_parts":[{"ct":"image/png","fn":"<synthetic>.png","payload_status":"stream_copied","payload_entry":"mms/0/parts/0.bin"}]}
        out=report({},[r],"0"*64,"Filtered <subset>",3)
        self.assertIn("1 of 3 records",out)
        self.assertIn("Filtered &lt;subset&gt;",out)
        self.assertIn("&lt;synthetic&gt;.png",out)
        self.assertIn("mms/0/parts/0.bin",out)
        self.assertIn("1700000000 seconds",out)

    def test_external_contact_annotations(self):
        from contact_labels import load_labels, annotations
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"labels.csv"
            p.write_text("address,name\n+15550100000,Synthetic <Name>\n",encoding="utf-8")
            labels,digest=load_labels(p)
            row={"_entry":"sms/0.json","address":"+15550100000","body":"test"}
            self.assertIn("Synthetic <Name>",annotations(row,labels))
            self.assertEqual(filter_records([row],"synthetic",labels=labels),[row])
            out=report({},[row],"0"*64,labels=labels,label_digest=digest)
            self.assertIn("Synthetic &lt;Name&gt;",out)
            self.assertIn("+15550100000",out)
            self.assertIn(digest,out)
            self.assertEqual(annotations({"address":"15550100000"},labels),"")
    def test_duplicate_contact_label_rejected(self):
        from contact_labels import load_labels
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"labels.csv"
            p.write_text("address,name\nexample,One\nexample,Two\n",encoding="utf-8")
            with self.assertRaises(ValueError):load_labels(p)
    def test_group_contact_annotation(self):
        from contact_labels import annotations
        row={"_addresses":[{"address":"one"},{"address":"two"},{"address":"insert-address-token"}]}
        self.assertEqual(annotations(row,{"one":"Alpha","two":"Beta","insert-address-token":"Ignore"}),"one: Alpha; two: Beta")

    def test_page_bounds(self):
        from viewer import page_records
        rows=list(range(205))
        self.assertEqual(page_records(rows,2),(list(range(200,205)),2,3))
        self.assertEqual(page_records(rows,99)[1],2)
        self.assertEqual(page_records([],99),([],0,1))
        self.assertEqual(page_records(rows,-5)[1],0)
    def test_nonintegral_timestamp(self):
        for value in (True,1.5,"1.5"," 12"):
            self.assertEqual(timestamp({"timestamp_unit":"milliseconds","date":value}),"Unknown")
    def test_external_digest_report(self):
        self.assertIn("Independent archive digest: matched",report({},[],"0"*64,external_verified=True))
        self.assertIn("internal consistency only",report({},[],"0"*64))
    def test_cli_summary(self):
        from verify_archive import summarize
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"test.zip";self.fixture(p)
            expected=hashlib.sha256(p.read_bytes()).hexdigest()
            result=summarize(p,expected)
            self.assertEqual(result["records"],1)
            self.assertTrue(result["external_digest_matched"])
            self.assertNotIn("synthetic",json.dumps(result))
            self.assertFalse(summarize(p)["external_digest_matched"])

if __name__=="__main__":unittest.main()

