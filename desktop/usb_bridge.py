"""Direct desktop-to-debug-Android bridge. No manual catalogs or MTP dialogs."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import uuid
from datetime import datetime,timezone
from adb_bridge import adb_executable,list_devices,sha256_file
PACKAGE="com.neverklear.mobileforensics"
URI="content://"+PACKAGE+".usb"
SERIAL=re.compile(r"[A-Za-z0-9_.:-]{1,128}\Z")
CATALOG=re.compile(r"catalog-[A-Za-z0-9_.-]{1,128}\.json\Z")
CONTACTS=re.compile(r"contacts-[A-Za-z0-9_.-]{1,128}\.json\Z")
EVIDENCE=re.compile(r"evidence-[a-f0-9-]{36}\.zip\Z")
DIGEST=re.compile(r"[0-9a-f]{64}\Z")
RESPONSE=re.compile(r"payload=([A-Za-z0-9_-]+)")
def available(adb=None,runner=subprocess.run):
    return list_devices(adb=adb or adb_executable(),runner=runner)
def call(serial,method,data=None,adb=None,runner=subprocess.run):
    if not isinstance(serial,str) or not SERIAL.fullmatch(serial):
        raise ValueError("Invalid ADB serial")
    if method not in ("ping","contacts","catalog","acquire","status","cancel"):
        raise ValueError("Unknown phone command")
    if method!="ping" and not isinstance(data,dict):
        raise ValueError("Missing command data")
    argument=base64.urlsafe_b64encode(
        json.dumps(data or {},separators=(",",":")).encode("utf-8")).decode("ascii").rstrip("=")
    if len(argument)>16384:raise ValueError("USB request too long")
    args=[adb or adb_executable(),"-s",serial,"shell","content","call","--uri",URI,"--method",method]
    if method!="ping":args+=["--arg",argument]
    result=runner(args,capture_output=True,text=True,timeout=180,check=False)
    if result.returncode:
        raise RuntimeError("Phone USB companion not available: "+(result.stderr or result.stdout).strip()[:350])
    match=RESPONSE.search(result.stdout)
    if match is None:
        raise RuntimeError("Phone returned no structured response. Enable USB trust in the companion app.")
    raw=match.group(1)
    try:payload=json.loads(base64.urlsafe_b64decode(raw+"="*((-len(raw))%4)))
    except (ValueError,UnicodeError) as error:
        raise RuntimeError("Invalid phone response") from error
    if not isinstance(payload,dict):raise ValueError("Invalid phone response shape")
    if payload.get("state")=="error":
        raise RuntimeError(str(payload.get("error","Phone rejected request"))[:400])
    return payload
def options(days=7,sms=True,mms=True,media=False,threads=None,case="USB-LAB",
            start_ms=None,end_ms=None,all_threads=False,contact_id=None):
    if type(days)!=int or days not in (0,7,30,90,365):
        raise ValueError("Invalid date window")
    if type(sms)!=bool or type(mms)!=bool or not(sms or mms):
        raise ValueError("Choose SMS or MMS")
    if type(media)!=bool or media and not mms:
        raise ValueError("MMS media requires MMS selection")
    if not isinstance(case,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{1,63}",case) or ".." in case:
        raise ValueError("Invalid case reference")
    if type(all_threads) is not bool:
        raise ValueError("Choose a valid acquisition scope")
    if all_threads and threads is not None:
        raise ValueError("All conversations and selected thread IDs are mutually exclusive")
    if contact_id is not None:
        if not isinstance(contact_id,str) or not re.fullmatch(r"[1-9][0-9]{0,17}",contact_id):
            raise ValueError("Invalid phone contact ID")
        if all_threads:
            raise ValueError("Contact-only and all-conversation scopes are mutually exclusive")
    if threads is not None:
        if not isinstance(threads,(tuple,list)) or not 1<=len(threads)<=50:
            raise ValueError("Select 1–50 conversations")
        if any(not isinstance(x,str) or not re.fullmatch(r"[1-9][0-9]{0,17}",x) for x in threads):
            raise ValueError("Invalid conversation ID")
        if len(set(threads))!=len(threads):raise ValueError("Duplicate conversations")
    result={"days":days,"sms":sms,"mms":mms,"media":media,
            "threads":list(threads or []),"all_threads":all_threads,"case":case}
    if contact_id is not None:result["contact_id"]=contact_id
    if start_ms is not None or end_ms is not None:
        if (type(start_ms)!=int or type(end_ms)!=int or
                start_ms<=0 or end_ms<=start_ms or end_ms>253402300799999):
            raise ValueError("Invalid custom UTC date boundaries")
        result.update(start_ms=start_ms,end_ms=end_ms)
    return result
def check_catalog(data):
    """Validate and reconcile provider-duplicated thread metadata for the UI.

    Exact original catalog bytes and their SHA-256 remain unchanged. Duplicate
    rows do NOT represent additional messages and their counts must not be
    added together. This is a display index, not a modification to evidence.
    """
    if not isinstance(data,dict) or data.get("schema")!="neverklear.usb_catalog.v1":
        raise ValueError("Invalid phone catalog format")
    rows=data.get("conversations")
    if not isinstance(rows,list) or len(rows)>1000:
        raise ValueError("Invalid catalog rows")
    unique={}
    duplicate_rows=0
    inconsistent_counts=0
    inconsistent_previews=0
    conflicting_names=0
    dropped_participants=0
    for row in rows:
        if (not isinstance(row,dict) or
                not isinstance(row.get("thread_id"),str) or
                not re.fullmatch(r"[1-9][0-9]{0,17}",row["thread_id"])):
            raise ValueError("Invalid catalog thread")
        for field in ("sms_count","mms_count"):
            value=row.get(field)
            if type(value) is not int or not 0<=value<=300000:
                raise ValueError("Invalid "+field+" in phone catalog")
        stamp=row.get("last_utc")
        if not isinstance(stamp,str) or len(stamp)>64:
            raise ValueError("Invalid phone catalog timestamp")
        snippet=row.get("preview")
        if not isinstance(snippet,str) or len(snippet)>2048:
            raise ValueError("Invalid phone catalog preview")
        people=row.get("participants")
        if not isinstance(people,list) or len(people)>32:
            raise ValueError("Invalid catalog contacts")
        normalized_people=[]
        for person in people:
            if not isinstance(person,dict):
                raise ValueError("Invalid catalog participant")
            address=person.get("address")
            name=person.get("name")
            if (not isinstance(address,str) or not 1<=len(address)<=256 or
                    "\x00" in address):
                raise ValueError("Invalid catalog participant number")
            if (name is not None and
                    (not isinstance(name,str) or len(name)>200 or "\x00" in name)):
                raise ValueError("Invalid contact name")
            normalized_people.append({"address":address,"name":name})
        thread_id=row["thread_id"]
        if thread_id not in unique:
            unique[thread_id]={**row,"participants":normalized_people}
            continue
        duplicate_rows+=1
        kept=unique[thread_id]
        for field in ("sms_count","mms_count"):
            if kept[field]!=row[field]:
                inconsistent_counts+=1
                # A preview count is advisory. Do NOT sum duplicate source rows.
                kept[field]=max(kept[field],row[field])
        if kept["last_utc"]!=stamp or kept["preview"]!=snippet:
            inconsistent_previews+=1
        if stamp>kept["last_utc"]:
            kept["last_utc"]=stamp
            kept["preview"]=snippet
        existing={p["address"]:p for p in kept["participants"]}
        for person in normalized_people:
            address=person["address"]
            if address in existing:
                old=existing[address]
                if old["name"] is None:
                    old["name"]=person["name"]
                elif person["name"] is not None and old["name"]!=person["name"]:
                    # Do not assert either conflicting saved contact identity.
                    old["name"]=None
                    conflicting_names+=1
            elif len(kept["participants"])<32:
                kept["participants"].append(person.copy())
                existing[address]=kept["participants"][-1]
            else:
                dropped_participants+=1
    data["conversations"]=list(unique.values())
    data["catalog_normalization"]={
        "duplicate_source_thread_rows":duplicate_rows,
        "inconsistent_preview_counts":inconsistent_counts,
        "inconsistent_preview_data":inconsistent_previews,
        "conflicting_contact_name_labels":conflicting_names,
        "extra_participants_omitted_from_preview":dropped_participants,
        "note":"Display-only reconciliation of repeated Telephony thread IDs; source JSON bytes, SHA-256 and SMS/MMS evidence are unchanged. Counts and names are not independently verified."
    }
    return data["conversations"]
def private_file(serial,filename,destination,adb=None):
    """Read the phone's protected provider over ADB, including release APKs.

    content read asks Android's ContentResolver for the file descriptor. The
    provider checks shell UID, DUMP permission and the user's in-app USB trust.
    Unlike run-as, it does not require android:debuggable=true or root.
    """
    if not CATALOG.fullmatch(filename) and not CONTACTS.fullmatch(filename) and not EVIDENCE.fullmatch(filename):
        raise ValueError("Unsafe private phone filename")
    if not isinstance(serial,str) or not SERIAL.fullmatch(serial):
        raise ValueError("Invalid ADB serial")
    uri=URI+"/file/"+filename
    proc=subprocess.Popen([adb or adb_executable(),"-s",serial,"exec-out",
           "content","read","--uri",uri],
           stdout=destination,stderr=subprocess.PIPE)
    try:
        _,stderr=proc.communicate(timeout=3600)
    except subprocess.TimeoutExpired as error:
        proc.kill()
        proc.communicate()
        raise RuntimeError("Phone content-provider transfer timed out") from error
    if proc.returncode:
        raise RuntimeError(
            "Unable to read the phone's protected USB evidence. Install the "
            "updated Neverklear sideload APK, enable USB trust and grant SMS "
            "access; then reconnect ADB. Device error: "+
            stderr.decode("utf-8","replace")[:280])
def check_contacts(data):
    if not isinstance(data,dict) or data.get("schema")!="neverklear.usb_contacts.v1":
        raise ValueError("Invalid phone contacts format")
    rows=data.get("contacts")
    if not isinstance(rows,list) or len(rows)>5000:
        raise ValueError("Invalid phone contacts count")
    seen=set()
    for row in rows:
        if not isinstance(row,dict):
            raise ValueError("Invalid phone contact")
        cid=row.get("contact_id")
        name=row.get("name")
        nums=row.get("numbers")
        if not isinstance(cid,str) or not re.fullmatch(r"[1-9][0-9]{0,17}",cid) or cid in seen:
            raise ValueError("Invalid or duplicate phone contact ID")
        seen.add(cid)
        if not isinstance(name,str) or not 1<=len(name)<=200:
            raise ValueError("Invalid contact display name")
        if not isinstance(nums,list) or not 1<=len(nums)<=24:
            raise ValueError("Invalid contact numbers")
        if any(not isinstance(num,str) or not 1<=len(num)<=256 for num in nums):
            raise ValueError("Invalid phone number")
    return rows


def contacts(serial,adb=None,runner=subprocess.run,reader=None):
    """Fetch *only* the phone's contacts directory, never its message catalog."""
    reply=call(serial,"contacts",{},adb,runner)
    name=reply.get("filename")
    sha=reply.get("sha256")
    if not isinstance(name,str) or not CONTACTS.fullmatch(name):
        raise ValueError("Invalid contacts file name")
    if not isinstance(sha,str) or not DIGEST.fullmatch(sha):
        raise ValueError("Invalid contacts file hash")
    if reader is None:
        with tempfile.TemporaryFile(mode="w+b") as stream:
            private_file(serial,name,stream,adb)
            stream.flush()
            stream.seek(0,os.SEEK_END)
            if stream.tell()>8*1024*1024:
                raise ValueError("Contact directory too large")
            stream.seek(0)
            raw=stream.read(8*1024*1024+1)
    else:
        raw=reader(serial,name)
    if len(raw)>8*1024*1024 or hashlib.sha256(raw).hexdigest()!=sha:
        raise ValueError("Contacts transfer SHA-256 or size invalid")
    parsed=json.loads(raw.decode("utf-8"))
    check_contacts(parsed)
    return parsed,sha


def catalog(serial,config,adb=None,runner=subprocess.run,reader=None):
    response=call(serial,"catalog",config,adb,runner)
    name=response.get("filename");sha=response.get("sha256")
    if not isinstance(name,str) or not CATALOG.fullmatch(name) or not isinstance(sha,str) or not DIGEST.fullmatch(sha):
        raise ValueError("Invalid phone metadata location or digest")
    if reader is None:
        # subprocess.Popen(stdout=...) requires an OS-backed writable handle.
        # BytesIO has no fileno(), causing the Windows 'fileno' error.
        # Keep the temporary catalog off the case directory until verified.
        with tempfile.TemporaryFile(mode="w+b") as output:
            private_file(serial,name,output,adb)
            output.flush()
            # Seek to EOF explicitly: Windows child handle offsets are not
            # guaranteed to advance Python's buffered file position.
            output.seek(0,os.SEEK_END)
            if output.tell()>8*1024*1024:
                raise ValueError("Phone catalog exceeds 8 MiB")
            output.seek(0)
            raw=output.read(8*1024*1024+1)
    else:
        raw=reader(serial,name)
    if len(raw)>8*1024*1024 or hashlib.sha256(raw).hexdigest()!=sha:
        raise ValueError("Phone catalog SHA-256 or size invalid")
    parsed=json.loads(raw.decode("utf-8"))
    check_catalog(parsed)
    return parsed,sha,raw
def acquire(serial,config,adb=None,runner=subprocess.run):
    answer=call(serial,"acquire",config,adb,runner)
    job=answer.get("job")
    if answer.get("state")!="running" or not isinstance(job,str) or not re.fullmatch(r"[a-f0-9-]{36}",job):
        raise RuntimeError("Phone did not start acquisition")
    return job
def progress(serial,job,adb=None,runner=subprocess.run):
    if not isinstance(job,str) or not re.fullmatch(r"[a-f0-9-]{36}",job):
        raise ValueError("Bad acquisition job")
    result=call(serial,"status",{"job":job},adb,runner)
    if result.get("state") not in ("running","complete","error"):
        raise ValueError("Invalid acquisition state")
    return result
def cancel(serial,adb=None,runner=subprocess.run):
    return call(serial,"cancel",{},adb,runner)
def receive(serial,filename,digest,folder,verify,adb=None,transfer=None,
            permission_context=None):
    if not isinstance(filename,str) or not EVIDENCE.fullmatch(filename):
        raise ValueError("Unsafe phone ZIP file")
    if not isinstance(digest,str) or not DIGEST.fullmatch(digest):
        raise ValueError("Missing phone ZIP SHA-256")
    folder=Path(folder).expanduser()
    if not folder.is_dir():raise ValueError("Case folder missing")
    dest=folder/filename
    log=Path(str(dest)+".transfer.json")
    if dest.exists() or log.exists():raise FileExistsError("ZIP already imported into this case")
    partial=folder/("."+filename+".partial-"+uuid.uuid4().hex)
    with open(partial,"xb") as output:
        if transfer is None:private_file(serial,filename,output,adb)
        else:transfer(serial,filename,output)
        output.flush();os.fsync(output.fileno())
    if sha256_file(partial)!=digest:
        raise ValueError("Source/destination digest mismatch; quarantine "+str(partial))
    manifest,records,result=verify(partial,digest)
    os.link(partial,dest)
    if sha256_file(dest)!=digest:raise ValueError("Published ZIP digest mismatch")
    # Record the AppOp access state observed immediately before the native
    # acquisition. The report still does not claim complete RCS history.
    observed=None
    if permission_context is not None:
        if not isinstance(permission_context,dict):
            raise ValueError("Invalid RCS permission audit state")
        observed={
            "android_api":permission_context.get("api"),
            "read_restricted_messages_mode":permission_context.get("mode"),
            "explicit_restricted_access":bool(permission_context.get("explicitly_allowed",False)),
            "note":"Source permission state observed before export; Android MMS-like records may contain RCS. Individual protocol not independently attested."
        }
    with open(log,"x",encoding="utf-8") as output:
        json.dump({"source":"USB shell-restricted ContentProvider","adb_serial":serial,
                   "phone_filename":filename,"source_sha256":digest,
                   "workstation_sha256":digest,"entry_hashes_verified":True,
                   "utc":datetime.now(timezone.utc).isoformat(),
                   "restricted_message_appop_at_acquisition":observed,
                   "attestation":"Transfer integrity; no independent source attestation"},output,indent=2)
        output.flush();os.fsync(output.fileno())
    try:partial.unlink()
    except OSError:pass
    return dest,manifest,records,result
