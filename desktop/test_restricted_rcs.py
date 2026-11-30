import unittest
from subprocess import CompletedProcess
from restricted_rcs import OP,PACKAGE,probe,set_access

class RestrictedMessagesTests(unittest.TestCase):
    def fake(self, initial="No operations.\nDefault mode: ignore", api="37",
             refused=False):
        state={"value":initial,"ops":[]}
        def runner(argv,**kw):
            self.assertEqual(argv[0:4],["adb","-s","pixel-123","shell"])
            cmd=argv[4:]
            state["ops"].append(cmd)
            if cmd==["getprop","ro.build.version.sdk"]:
                return CompletedProcess(argv,0,api,"")
            if cmd==["appops","get",PACKAGE,OP]:
                return CompletedProcess(argv,0,state["value"],"")
            if cmd==["appops","set",PACKAGE,OP,"allow"]:
                if refused:return CompletedProcess(argv,1,"","SecurityException")
                state["value"]="READ_RESTRICTED_MESSAGES: allow"
                return CompletedProcess(argv,0,"","")
            if cmd==["appops","set",PACKAGE,OP,"default"]:
                state["value"]="No operations.\nDefault mode: ignore"
                return CompletedProcess(argv,0,"","")
            self.fail("Unexpected command: "+repr(cmd))
        return runner,state
    def test_one_time_grant_and_reversible_reset(self):
        runner,state=self.fake()
        first=probe("pixel-123","adb",runner)
        self.assertEqual(first["mode"],"unconfigured")
        self.assertFalse(first["explicitly_allowed"])
        self.assertTrue(set_access("pixel-123",True,"adb",runner)["explicitly_allowed"])
        self.assertIn(["appops","set",PACKAGE,OP,"allow"],state["ops"])
        self.assertEqual(probe("pixel-123","adb",runner)["mode"],"allow")
        self.assertEqual(set_access("pixel-123",False,"adb",runner)["mode"],"unconfigured")
        self.assertFalse(any("android.app.role.SMS" in str(cmd) for cmd in state["ops"]))
    def test_no_action_needed_if_already_allowed(self):
        run,state=self.fake("READ_RESTRICTED_MESSAGES: allow")
        set_access("pixel-123",True,"adb",run)
        self.assertFalse(any(cmd[0:2]==["appops","set"] for cmd in state["ops"]))
    def test_unsupported_api_not_modified(self):
        run,state=self.fake(api="29")
        self.assertEqual(probe("pixel-123","adb",run)["mode"],"not_applicable")
        with self.assertRaisesRegex(RuntimeError,"unavailable"):
            set_access("pixel-123",True,"adb",run)
        self.assertFalse(any(cmd[0:2]==["appops","set"] for cmd in state["ops"]))
    def test_rejected_grant_never_claims_success(self):
        run,_=self.fake(refused=True)
        with self.assertRaisesRegex(RuntimeError,"SecurityException"):
            set_access("pixel-123",True,"adb",run)
    def test_bad_serial_and_invalid_intent(self):
        with self.assertRaises(ValueError):probe("pixel; rm -rf /","adb",None)
        run,_=self.fake()
        with self.assertRaises(ValueError):set_access("pixel-123","allow","adb",run)

    def test_explicit_default_mode_and_unavailable(self):
        run,_=self.fake("READ_RESTRICTED_MESSAGES: default")
        self.assertEqual(probe("pixel-123","adb",run)["mode"],"default")
        self.assertFalse(probe("pixel-123","adb",run)["explicitly_allowed"])
    def test_short_op_token_rendering(self):
        run,_=self.fake("android:read_restricted_messages: allow")
        self.assertTrue(probe("pixel-123","adb",run)["explicitly_allowed"])
if __name__=="__main__":unittest.main()
