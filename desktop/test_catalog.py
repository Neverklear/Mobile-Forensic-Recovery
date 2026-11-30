import json,tempfile,unittest
from pathlib import Path
from catalog import read_catalog,make_request,save_request,describe_thread

def sample():
    return {"schema":"neverklear.conversation_catalog.v1",
            "case_reference":"LAB-003","source":"android_telephony_threads_provider",
            "device_manufacturer":"Google","device_model":"Pixel 10 Pro XL",
            "device_android_api":37,
            "conversations":[{"thread_id":"44","participants":[
                {"address":"+15550001111","display_name":"Alpha"},
                {"address":"+15550002222","display_name":None}]},
                {"thread_id":"57","participants":[]}]}

class CatalogTests(unittest.TestCase):
    def test_catalog_and_request(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"phone.json";path.write_text(json.dumps(sample()))
            c,h=read_catalog(path)
            self.assertIn("Alpha",describe_thread(c["conversations"][0]))
            req=make_request(c,h,["44"],7,True,True,False)
            self.assertEqual(req["thread_ids"],["44"])
            saved,digest=save_request(td,req)
            self.assertTrue(saved.exists())
            self.assertEqual(len(digest),64)
            with self.assertRaises(FileExistsError):save_request(td,req)
    def test_absent_thread_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"phone.json";path.write_text(json.dumps(sample()))
            c,h=read_catalog(path)
            with self.assertRaisesRegex(ValueError,"not present"):
                make_request(c,h,["700"],7,True,True,False)
    def test_all_threads_is_not_allowed_in_explicit_request(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"phone.json";p.write_text(json.dumps(sample()))
            c,h=read_catalog(p)
            with self.assertRaisesRegex(ValueError,"1–50"):
                make_request(c,h,[],0,True,True,False)

    def test_catalogs_sorted_latest_first(self):
        from catalog import discover_phone_catalogs
        from subprocess import CompletedProcess
        def fake_run(argv,**kwargs):
            if argv[1]=="devices":
                return CompletedProcess(argv,0,"List of devices attached\nabc123\tdevice\n","")
            if "/sdcard/Download" in argv[4]:
                return CompletedProcess(argv,0,
                    "/sdcard/Download/neverklear-catalog-1796056188519.json\n"+
                    "/sdcard/Download/neverklear-catalog-1796056188500.json\n"+
                    "/sdcard/Download/private-messages.json\n","")
            return CompletedProcess(argv,0,
                    "/sdcard/Documents/neverklear-catalog-1796056188520.json\n","")
        self.assertEqual(discover_phone_catalogs("abc123","adb",fake_run),[
            "/sdcard/Documents/neverklear-catalog-1796056188520.json",
            "/sdcard/Download/neverklear-catalog-1796056188519.json",
            "/sdcard/Download/neverklear-catalog-1796056188500.json"])

    def test_untrusted_contacts_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            d=sample()
            d["conversations"][0]["participants"][0]["address"]="x"*257
            p=Path(td)/"phone.json";p.write_text(json.dumps(d))
            with self.assertRaises(ValueError):read_catalog(p)
if __name__=="__main__":unittest.main()
