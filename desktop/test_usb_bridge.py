import base64,hashlib,json,unittest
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
    def test_trust_denial(self):
        with self.assertRaisesRegex(RuntimeError,"USB trust"):
            call("123","ping",adb="adb",
                 runner=self.fake({"state":"error","error":"USB trust not enabled"}))
if __name__=="__main__":unittest.main()
