"""Reversible, explicitly approved Android restricted-message access over authorized ADB.

On Android 17 some E2EE RCS messages are hidden from normal third-party MMS
queries. AOSP TelephonyProvider allows READ_RESTRICTED_MESSAGES AppOp to
expose those records without assuming the default SMS role. This is
platform-/build-dependent and never proves complete RCS history.
"""
import re
import subprocess
from adb_bridge import adb_executable
from usb_bridge import PACKAGE, SERIAL

OP="READ_RESTRICTED_MESSAGES"
MIN_API=36  # Android 17 (37) confirmed; Android 16 builds may vary.
_MODE=re.compile(r"(?:READ_RESTRICTED_MESSAGES|read_restricted_messages)\s*:\s*(allow|ignore|deny|default|foreground)\b",re.I)

def _run(serial,arguments,adb=None,runner=subprocess.run):
    if not isinstance(serial,str) or not SERIAL.fullmatch(serial):
        raise ValueError("Select a valid authorized ADB phone")
    command=[adb or adb_executable(),"-s",serial,"shell",*arguments]
    result=runner(command,check=False,capture_output=True,text=True,timeout=30)
    if result.returncode:
        raise RuntimeError("Android rejected the restricted-message operation: "+
            (result.stderr or result.stdout).strip()[:400])
    return result.stdout or ""

def probe(serial,adb=None,runner=subprocess.run):
    raw=_run(serial,["getprop","ro.build.version.sdk"],adb,runner).strip()
    if not raw.isdecimal() or not 1<=int(raw)<=100:
        raise RuntimeError("Could not establish Android API level")
    api=int(raw)
    if api<MIN_API:
        return {"api":api,"mode":"not_applicable","supported":False,"explicitly_allowed":False}
    try:
        value=_run(serial,["appops","get",PACKAGE,OP],adb,runner)
    except RuntimeError as exc:
        # Some OEMs do not expose this AppOp; never claim success.
        return {"api":api,"mode":"unavailable","supported":False,
                "explicitly_allowed":False,"reason":str(exc)}
    found=_MODE.search(value)
    if found:mode=found.group(1).lower()
    elif "no operations" in value.lower():mode="unconfigured"
    else:mode="unknown"
    return {"api":api,"mode":mode,"supported":True,
            "explicitly_allowed":mode=="allow"}

def set_access(serial,allow,adb=None,runner=subprocess.run):
    """Call ONLY after an explicit desktop confirmation by the phone custodian."""
    if type(allow) is not bool:
        raise ValueError("Explicit allow/revoke choice required")
    before=probe(serial,adb,runner)
    if not before["supported"]:
        raise RuntimeError("Restricted RCS AppOp is unavailable on this Android build")
    if allow and before["explicitly_allowed"]:
        return before
    # Restores platform-defined default on revoke rather than setting a
    # persistent deny or changing the default SMS app / messaging behavior.
    _run(serial,["appops","set",PACKAGE,OP,"allow" if allow else "default"],adb,runner)
    after=probe(serial,adb,runner)
    if allow and not after["explicitly_allowed"]:
        raise RuntimeError("Android did not confirm restricted-message access")
    if not allow and after["mode"]=="allow":
        raise RuntimeError("Restricted-message access remains allowed after reset")
    return after
