import base64,hashlib,json,unittest
from unittest import mock
from subprocess import CompletedProcess
from usb_bridge import call,options,catalog,receive,contacts,check_contacts,private_file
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
    def test_explicit_all_scope_and_reject_ambiguous_selection(self):
        request=options(days=90,all_threads=True,case="CASE-ALL")
        self.assertIs(request["all_threads"],True)
        self.assertEqual(request["threads"],[])
        with self.assertRaises(ValueError):
            options(all_threads=True,threads=["42"])
        with self.assertRaises(ValueError):
            options(all_threads=1)
        with self.assertRaises(ValueError):
            options(threads=[])

    def test_contact_directory_does_not_request_messages(self):
        raw=json.dumps({"schema":"neverklear.usb_contacts.v1","contacts":[
            {"contact_id":"42","name":"Synthetic Person",
             "numbers":["+1 555 000 0001"]}]}).encode("utf-8")
        digest=hashlib.sha256(raw).hexdigest()
        reply={"state":"ready","filename":"contacts-abc123.json","sha256":digest}
        def fake_contacts_call(arguments,**kwargs):
            self.assertEqual(arguments[7],"content://com.neverklear.mobileforensics.usb")
            self.assertEqual(arguments[9],"contacts")
            return self.fake(reply)(arguments,**kwargs)
        data,verified=contacts("123",adb="adb",runner=fake_contacts_call,
                              reader=lambda serial,filename:raw)
        self.assertEqual(verified,digest)
        self.assertEqual(data["contacts"][0]["name"],"Synthetic Person")
        self.assertEqual(data["contacts"][0]["contact_id"],"42")

    def test_bad_contact_directory_rejected_before_ui(self):
        with self.assertRaisesRegex(ValueError,"Invalid or duplicate"):
            check_contacts({"schema":"neverklear.usb_contacts.v1","contacts":[
                {"contact_id":"42","name":"Synthetic","numbers":["1234567890"]},
                {"contact_id":"42","name":"Duplicate","numbers":["9999999999"]}]})
        with self.assertRaisesRegex(ValueError,"Invalid phone contacts"):
            check_contacts({"schema":"wrong","contacts":[]})

    def test_contact_catalog_options_fail_closed(self):
        self.assertEqual(options(contact_id="42")["contact_id"],"42")
        self.assertEqual(options(contact_id="42",threads=["12"])["threads"],["12"])
        with self.assertRaises(ValueError):options(contact_id="42",all_threads=True)
        with self.assertRaises(ValueError):options(contact_id="")
        with self.assertRaises(ValueError):options(contact_id="0")

    def test_catalog_transfer_needs_no_file_dialog(self):
        raw=json.dumps({"schema":"neverklear.usb_catalog.v1","conversations":[
            {"thread_id":"42","participants":[{"address":"+15550001","name":"Synthetic"}],
             "sms_count":2,"mms_count":0,"preview":"Hello",
             "last_utc":"2026-11-30T16:35:00Z"}]}).encode()
        sha=hashlib.sha256(raw).hexdigest()
        fake=self.fake({"state":"ready","filename":"catalog-123.json","sha256":sha,"threads":1})
        catalog_obj,check,original=catalog("123",{"days":7,"sms":True,"mms":True},
           adb="adb",runner=fake,reader=lambda serial,name:raw)
        self.assertEqual(check,sha)
        self.assertEqual(catalog_obj["conversations"][0]["preview"],"Hello")
    def test_release_sideload_transfer_uses_protected_provider_not_run_as(self):
        import tempfile
        class Process:
            returncode=0
            def communicate(self,timeout):
                self.timeout=timeout
                return b"",b""
        fake=Process()
        with tempfile.TemporaryFile(mode="w+b") as stream:
            with mock.patch("usb_bridge.subprocess.Popen",return_value=fake) as subprocess_mock:
                private_file("SERIAL123","catalog-synthetic.json",stream,adb="adb")
            subprocess_mock.assert_called_once()
            args=subprocess_mock.call_args.args[0]
            self.assertEqual(args,[
                "adb","-s","SERIAL123","exec-out","content","read","--uri",
                "content://com.neverklear.mobileforensics.usb/file/catalog-synthetic.json",
            ])
            self.assertNotIn("run-as",args)
            self.assertEqual(subprocess_mock.call_args.kwargs["stdout"],stream)
            self.assertEqual(fake.timeout,3600)

    def test_provider_transfer_rejects_unsafe_file_names(self):
        import tempfile
        with tempfile.TemporaryFile(mode="w+b") as stream:
            with self.assertRaisesRegex(ValueError,"Unsafe private"):
                private_file("SERIAL123","../private.xml",stream,adb="adb")
            with self.assertRaisesRegex(ValueError,"Invalid ADB serial"):
                private_file("bad serial","catalog-123.json",stream,adb="adb")

    def test_provider_transfer_failure_explains_sideload_requirements(self):
        import tempfile
        class Process:
            returncode=1
            def communicate(self,timeout):
                return b"",b"Permission Denial"
        with tempfile.TemporaryFile(mode="w+b") as stream:
            with mock.patch("usb_bridge.subprocess.Popen",return_value=Process()):
                with self.assertRaisesRegex(RuntimeError,"updated Neverklear sideload APK"):
                    private_file("SERIAL123","contacts-abc123.json",stream,adb="adb")

    def test_real_catalog_usb_stream_uses_os_backed_handle(self):
        raw=json.dumps({"schema":"neverklear.usb_catalog.v1",
            "conversations":[{"thread_id":"42","participants":[],
                 "sms_count":1,"mms_count":0,"preview":"Synthetic",
                 "last_utc":"2026-11-30T16:35:00Z"}]}).encode()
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

    def test_repeated_phone_thread_rows_are_reconciled_without_changing_source(self):
        duplicated={"schema":"neverklear.usb_catalog.v1","conversations":[
            {"thread_id":"42","sms_count":3,"mms_count":1,
             "last_utc":"2026-11-30T12:00:00Z","preview":"Synthetic preview",
             "participants":[{"address":"+15550001111","name":"A"}]},
            {"thread_id":"42","sms_count":3,"mms_count":1,
             "last_utc":"2026-11-30T12:00:00Z","preview":"Synthetic preview",
             "participants":[{"address":"+15550002222","name":"B"}]},
            {"thread_id":"57","sms_count":0,"mms_count":2,
             "last_utc":"2026-11-30T12:05:00Z","preview":"Second thread",
             "participants":[]}]}
        raw=json.dumps(duplicated).encode()
        digest=hashlib.sha256(raw).hexdigest()
        response={"state":"ready","filename":"catalog-123.json",
                  "sha256":digest,"threads":3}
        parsed,verified,original=catalog("123",{"days":7,"sms":True,"mms":True},
            adb="adb",runner=self.fake(response),reader=lambda serial,name:raw)
        self.assertEqual(original,raw)
        self.assertEqual(verified,digest)
        self.assertEqual(len(parsed["conversations"]),2)
        self.assertEqual(parsed["conversations"][0]["thread_id"],"42")
        self.assertEqual(parsed["conversations"][0]["sms_count"],3)
        self.assertEqual(len(parsed["conversations"][0]["participants"]),2)
        self.assertEqual(parsed["catalog_normalization"]["duplicate_source_thread_rows"],1)

    def test_duplicate_preview_count_does_not_inflate_message_counts(self):
        from usb_bridge import check_catalog
        data={"schema":"neverklear.usb_catalog.v1","conversations":[
            {"thread_id":"5","sms_count":2,"mms_count":1,
             "last_utc":"2026-11-30T12:00:00Z","preview":"One",
             "participants":[{"address":"+15550001111","name":"First"}]},
            {"thread_id":"5","sms_count":5,"mms_count":1,
             "last_utc":"2026-11-30T12:10:00Z","preview":"Two",
             "participants":[{"address":"+15550001111","name":"Second"}]}]}
        check_catalog(data)
        self.assertEqual(data["conversations"][0]["sms_count"],5)
        self.assertEqual(data["conversations"][0]["preview"],"Two")
        self.assertIsNone(data["conversations"][0]["participants"][0]["name"])
        stats=data["catalog_normalization"]
        self.assertEqual(stats["inconsistent_preview_counts"],1)
        self.assertEqual(stats["conflicting_contact_name_labels"],1)
        self.assertEqual(stats["inconsistent_preview_data"],1)


    def test_verified_zip_logs_restricted_appop_state(self):
        import tempfile,hashlib
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            payload=b"synthetic mock ZIP only"
            digest=hashlib.sha256(payload).hexdigest()
            def writer(serial,name,stream):stream.write(payload)
            def verifier(path,expected):
                self.assertEqual(expected,digest)
                self.assertEqual(Path(path).read_bytes(),payload)
                return {"case_reference":"SYNTHETIC"},[],digest
            path,manifest,rows,confirmed=receive("123",
                "evidence-12345678-1234-4234-8234-1234567890ab.zip",
                digest,d,verifier,transfer=writer,
                permission_context={"api":37,"mode":"allow",
                                    "explicitly_allowed":True})
            sidecar=json.loads(Path(str(path)+".transfer.json").read_text())
            self.assertEqual(
                sidecar["restricted_message_appop_at_acquisition"]["read_restricted_messages_mode"],
                "allow")
            self.assertEqual(sidecar["source_sha256"],digest)
            self.assertEqual(path.read_bytes(),payload)
            self.assertEqual(confirmed,digest)
    def test_trust_denial(self):
        with self.assertRaisesRegex(RuntimeError,"USB trust"):
            call("123","ping",adb="adb",
                 runner=self.fake({"state":"error","error":"USB trust not enabled"}))
if __name__=="__main__":unittest.main()
