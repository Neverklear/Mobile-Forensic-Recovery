import tempfile
import json
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from zipfile import ZipFile
from adb_bridge import parse_devices,validate_remote,pull_verified,sha256_file,device_sha256,discover_exports,default_import_folder,destination_for_export


class BridgeTests(unittest.TestCase):
    def test_parse(self):
        output="List of devices attached\nabc123\tdevice product:xy model:a\noffline\toffline\nother\tunauthorized\nemulator-5554\tdevice\n"
        self.assertEqual(parse_devices(output),["abc123","emulator-5554"])

    def test_paths(self):
        for bad in ["/sdcard/../secret.zip","/data/data/app/messages.db",
                    "/sdcard/Download/a.zip;rm -rf /","/sdcard/Download//x.zip",
                    "/sdcard/Download/../x.zip","/sdcard/Download/a.txt"]:
            with self.assertRaises(ValueError):validate_remote(bad)
        self.assertEqual(validate_remote("/sdcard/Download/abc.zip"),"/sdcard/Download/abc.zip")

    def test_transfer(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/"source.zip"
            with ZipFile(source,"w") as z:z.writestr("manifest.json","{}")
            digest=sha256_file(source)
            def fake_run(argv,**kwargs):
                if argv[1]=="devices":
                    return CompletedProcess(argv,0,"List of devices attached\nabc123\tdevice\n","")
                if argv[1]=="-s" and argv[3]=="shell":
                    return CompletedProcess(argv,0,f"{digest}  /sdcard/Download/example.zip\n","")
                if argv[1]=="-s" and argv[3]=="pull":
                    Path(argv[-1]).write_bytes(source.read_bytes())
                    return CompletedProcess(argv,0,"","")
                raise AssertionError(argv)
            def verify(path,expected):
                self.assertEqual(sha256_file(path),expected)
                return {"valid":True},[],expected
            dst=Path(tmp)/"output.zip"
            m,records,h=pull_verified("abc123","/sdcard/Download/example.zip",dst,digest,verify,adb="adb",runner=fake_run)
            self.assertEqual((m,records,h),({"valid":True},[],digest))
            self.assertTrue(dst.exists())
            log=json.loads(Path(str(dst)+'.transfer.json').read_text(encoding='utf-8'))
            self.assertEqual(log['received_sha256'],digest)
            self.assertEqual(log['source_sha256'],digest)
            self.assertTrue(log['phone_adb_sha256_matched'])
            self.assertTrue(log['external_source_hash_matched'])
            self.assertEqual(log['independent_source_sha256'],digest)
            self.assertEqual(log['adb_serial'],'abc123')
            with self.assertRaises(ValueError):
                pull_verified("abc123","/sdcard/Download/example.zip",dst,digest,verify,adb="adb",runner=fake_run)

    def test_no_manual_hash_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/"source.zip"
            with ZipFile(source,"w") as z:z.writestr("manifest.json","{}")
            digest=sha256_file(source)
            def fake_run(argv,**kwargs):
                if argv[1]=="devices":
                    return CompletedProcess(argv,0,"List of devices attached\nabc123\tdevice\n","")
                if argv[3]=="shell":
                    self.assertEqual(argv[4], "sha256sum /sdcard/Download/test.zip")
                    return CompletedProcess(argv,0,f"{digest}  /sdcard/Download/test.zip\n","")
                if argv[3]=="pull":
                    Path(argv[-1]).write_bytes(source.read_bytes())
                    return CompletedProcess(argv,0,"","")
                raise AssertionError(argv)
            def verify(path, expected):
                self.assertEqual(expected,digest)
                return {},[],digest
            dest=Path(tmp)/"output.zip"
            _,_,result=pull_verified("abc123","/sdcard/Download/test.zip",
                                      dest,None,verify,adb="adb",runner=fake_run)
            self.assertEqual(result,digest)
            log=json.loads(Path(str(dest)+".transfer.json").read_text(encoding="utf-8"))
            self.assertFalse(log["external_source_hash_matched"])
            self.assertIsNone(log["independent_source_sha256"])
            self.assertTrue(log["phone_adb_sha256_matched"])

    def test_source_mismatch_blocks_transfer(self):
        with tempfile.TemporaryDirectory() as tmp:
            calls=[]
            def fake_run(argv,**kwargs):
                calls.append(argv)
                if argv[1]=="devices":
                    return CompletedProcess(argv,0,"List of devices attached\nabc123\tdevice\n","")
                if argv[3]=="shell":
                    return CompletedProcess(argv,0,("f"*64)+"  /sdcard/Download/test.zip\n","")
                raise AssertionError("Must not transfer after independent mismatch")
            with self.assertRaisesRegex(ValueError,"independently supplied"):
                pull_verified("abc123","/sdcard/Download/test.zip",
                    Path(tmp)/"out.zip","e"*64,None,adb="adb",runner=fake_run)
            self.assertEqual(len(calls),2)

    def test_phone_hash_command_quoted(self):
        def fake_run(argv,**kwargs):
            self.assertEqual(argv[4],"sha256sum '/sdcard/Download/a b.zip'")
            return CompletedProcess(argv,0,("a"*64)+"  /sdcard/Download/a b.zip\n","")
        self.assertEqual(device_sha256("abc","/sdcard/Download/a b.zip","adb",fake_run),"a"*64)


    def test_discover_only_named_exports_in_downloads_or_documents(self):
        calls=[]
        def fake_run(argv,**kwargs):
            calls.append(argv)
            if argv[1]=="devices":
                return CompletedProcess(argv,0,"List of devices attached\nabc123\tdevice\n","")
            if argv[3]=="shell" and "/sdcard/Download" in argv[4]:
                return CompletedProcess(argv,0,(
                    "/sdcard/Download/neverklear-evidence-1796056188519.zip\n"
                    "/sdcard/Download/other-personal-file.zip\n"
                    "/sdcard/Download/neverklear-evidence-1796056188518.zip\n"
                    "/sdcard/Download/neverklear-evidence-123.zip\n"),"")
            if argv[3]=="shell" and "/sdcard/Documents" in argv[4]:
                return CompletedProcess(argv,0,(
                    "/sdcard/Documents/neverklear-evidence-1796056188520.zip\n"
                    "/sdcard/Documents/not-an-export.zip\n"),"")
            raise AssertionError(argv)
        result=discover_exports("abc123",adb="adb",runner=fake_run)
        self.assertEqual(result,[
            "/sdcard/Documents/neverklear-evidence-1796056188520.zip",
            "/sdcard/Download/neverklear-evidence-1796056188519.zip",
            "/sdcard/Download/neverklear-evidence-1796056188518.zip",
        ])
        self.assertEqual(len(calls),3)
        self.assertTrue(all("neverklear-evidence-*.zip" in c[4] for c in calls[1:]))

    def test_discover_handles_missing_optional_documents_folder(self):
        def fake_run(argv,**kwargs):
            if argv[1]=="devices":
                return CompletedProcess(argv,0,"List of devices attached\nabc123\tdevice\n","")
            if argv[3]=="shell" and "/sdcard/Download" in argv[4]:
                return CompletedProcess(argv,0,
                    "/sdcard/Download/neverklear-evidence-1796056188519.zip\n","")
            return CompletedProcess(argv,1,"","find: /sdcard/Documents: No such file or directory")
        self.assertEqual(discover_exports("abc123",adb="adb",runner=fake_run),[
            "/sdcard/Download/neverklear-evidence-1796056188519.zip"])

    def test_discover_refuses_unexpected_device_and_io_errors(self):
        def unauthorized(argv,**kwargs):
            return CompletedProcess(argv,0,"List of devices attached\nother\tdevice\n","")
        with self.assertRaisesRegex(RuntimeError,"authorized"):
            discover_exports("abc123",adb="adb",runner=unauthorized)
        def broken(argv,**kwargs):
            if argv[1]=="devices":
                return CompletedProcess(argv,0,"List of devices attached\nabc123\tdevice\n","")
            return CompletedProcess(argv,1,"","permission denied")
        with self.assertRaisesRegex(RuntimeError,"Failed to list"):
            discover_exports("abc123",adb="adb",runner=broken)


    def test_destination_is_local_and_retains_phone_zip_filename(self):
        with tempfile.TemporaryDirectory() as tmp:
            remote="/sdcard/Download/neverklear-evidence-1796056188519.zip"
            self.assertEqual(destination_for_export(tmp,remote),
                             Path(tmp)/"neverklear-evidence-1796056188519.zip")
            with self.assertRaisesRegex(ValueError,"absolute"):
                destination_for_export("This PC/Pixel/Download",remote)
            with self.assertRaisesRegex(ValueError,"timestamp-named"):
                destination_for_export(tmp,"/sdcard/Download/unrelated.zip")
            target=Path(tmp)/"not-a-directory"
            target.write_text("contents")
            with self.assertRaisesRegex(ValueError,"not a directory"):
                destination_for_export(target,remote)

    def test_default_folder_is_outside_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = {"LOCALAPPDATA":tmp} if __import__("os").name=="nt" else {"XDG_DATA_HOME":tmp}
            expected=Path(tmp)/"Neverklear"/"ForensicImports"
            self.assertEqual(default_import_folder(environ=base,home=Path(tmp)),expected)
            self.assertTrue(expected.is_absolute())

    def test_mismatch_quarantine(self):
        with tempfile.TemporaryDirectory() as tmp:
            def run(argv,**kwargs):
                if argv[1]=="devices":
                    return CompletedProcess(argv,0,"List of devices attached\nabc123\tdevice\n","")
                if argv[3]=="shell":
                    return CompletedProcess(argv,0,("0"*64)+"  /sdcard/Download/evidence.zip\n","")
                Path(argv[-1]).write_bytes(b"bad")
                return CompletedProcess(argv,0,"","")
            dest=Path(tmp)/"output.zip"
            with self.assertRaisesRegex(ValueError,"mismatch"):
                pull_verified("abc123","/sdcard/Download/evidence.zip",dest,"0"*64,None,adb="adb",runner=run)
            self.assertFalse(dest.exists())
            self.assertEqual(len(list(Path(tmp).glob("*.partial-*"))),1)

if __name__=="__main__":unittest.main()
