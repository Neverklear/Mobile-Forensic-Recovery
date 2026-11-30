import tempfile,unittest
from pathlib import Path
from pdf_report import export_pdf

class PdfReportTests(unittest.TestCase):
    def test_import_is_optional_until_export(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/"source.zip"
            source.write_bytes(b"synthetic")
            import hashlib
            digest=hashlib.sha256(source.read_bytes()).hexdigest()
            target=Path(folder)/"test.pdf"
            try:
                result=export_pdf(target,{"case_reference":"LAB-TEST","sms_count":1,"mms_count":0},
                    [{"_entry":"sms/0.json","thread_id":"1","body":"<synthetic>",
                      "date":"1700000000000","timestamp_unit":"milliseconds",
                      "type":"1","address":"+15550001111"}],digest,source)
            except RuntimeError as exc:
                if "Install it once" in str(exc):self.skipTest("ReportLab not installed in this runner")
                raise
            self.assertTrue(target.read_bytes().startswith(b"%PDF"))
            self.assertEqual(len(result),64)
            with self.assertRaises(FileExistsError):
                export_pdf(target,{},[],digest,source)
if __name__=="__main__":unittest.main()
