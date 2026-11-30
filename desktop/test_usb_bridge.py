import base64,hashlib,json,unittest
from unittest import mock
from subprocess import CompletedProcess
from usb_bridge import call,options,catalog
class DirectBridgeTests(unittest.TestCase):
    def fake(self,reply):
        def run(args,**kwargs):
            self.assertEqual(args[4:7],["content","call","--uri"])
            encoded=base64.urlsafe_b64encode(json.dumps(reply).encode()).decode().rstrip("=")
            return CompletedProcess(args,0,"Result: Bundle[{payload="+encoded+"}]","")
        return run
    def test_options(self):
        self.assertEqual(options(7,True,True,False,["42"])["threads"],["42"])
        with self.assertRaises(ValueError):options(7,False,False)
        with self.assertRaises(ValueError):options(7,True,False,True)
        with self.assertRaises(ValueError):options(7,True,True,False,["42","42"])
    def test_catalog_transfer_needs_no_file_dialog(self):
        raw=json.dumps({"schema":"neverklear.usb_catalog.v1","conversations":[
            {"thread_id":"42","participants":[{"address":"+15550001","name":"Synthetic"}],
             "sms_count":2,"mms_count":0,"preview":"Hello"}]}).encode()
        sha=hashlib.sha256(raw).hexdigest()
        fake=self.fake({"state":"ready","filename":"catalog-123.json","sha256":sha,"threads":1})
        catalog_obj,check,original=catalog("123",{"days":7,"sms":True,"mms":True},
           adb="adb",runner=fake,reader=lambda serial,name:raw)
        self.assertEqual(check,sha)
        self.assertEqual(catalog_obj["conversations"][0]["preview"],"Hello")
    def test_real_catalog_usb_stream_uses_os_backed_handle(self):
        raw=json.dumps({"schema":"neverklear.usb_catalog.v1",
            "conversations":[{"thread_id":"42","participants":[],
                 "sms_count":1,"mms_count":0,"preview":"Synthetic"}]}).encode()
        digest=hashlib.sha256(raw).hexdigest()
        response={"state":"ready","filename":"catalog-123.json",
                  "sha256":digest,"threads":1}
        def write_private(serial,filename,output,adb):
            # This reproduces subprocess.Popen's requirement. BytesIO fails.
            self.assertGreaterEqual(output.fileno(),0)
            output.write(raw)
        with mock.patch("usb_bridge.private_file",side_effect=write_private) as filemock:
            parsed,sha,received=catalog("123",{"days":7,"sms":True,"mms":True},
                         adb="adb",runner=self.fake(response))
        filemock.assert_called_once()
        self.assertEqual(parsed["conversations"][0]["thread_id"],"42")
        self.assertEqual(received,raw)
        self.assertEqual(sha,digest)

    def test_os_backed_catalog_stream_rejects_hash_mismatch(self):
        raw=b'{"schema":"neverklear.usb_catalog.v1","conversations":[]}'
        response={"state":"ready","filename":"catalog-123.json",
                  "sha256":"f"*64,"threads":0}
        with mock.patch("usb_bridge.private_file",side_effect=lambda s,n,f,a:f.write(raw)):
            with self.assertRaisesRegex(ValueError,"SHA-256"):
                catalog("123",{"days":7,"sms":True,"mms":True},
                         adb="adb",runner=self.fake(response))

    def test_trust_denial(self):
        with self.assertRaisesRegex(RuntimeError,"USB trust"):
            call("123","ping",adb="adb",
                 runner=self.fake({"state":"error","error":"USB trust not enabled"}))
if __name__=="__main__":unittest.main()
