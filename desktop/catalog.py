"""Read-only SMS/MMS conversation catalog and explicit operator acquisition requests."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import re
import uuid
import os
import subprocess

CATALOG_SCHEMA="neverklear.conversation_catalog.v1"
REQUEST_SCHEMA="neverklear.acquisition_request.v1"
MAX_CATALOG=12*1024*1024
MAX_REQUEST=64*1024
CASE=re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,63}$")
SHA=re.compile(r"^[0-9a-f]{64}$")
THREAD=re.compile(r"^[1-9][0-9]{0,17}$")
DAYS={0,7,30,90,365}

def no_duplicates(pairs):
    o={}
    for key,val in pairs:
        if key in o:raise ValueError("Duplicate JSON key")
        o[key]=val
    return o

def validate_catalog(data):
    if not isinstance(data,dict) or data.get("schema")!=CATALOG_SCHEMA:
        raise ValueError("Unsupported phone catalog")
    case=data.get("case_reference")
    if not isinstance(case,str) or not CASE.fullmatch(case) or ".." in case:
        raise ValueError("Invalid case ID")
    if data.get("source")!="android_telephony_threads_provider":
        raise ValueError("Unexpected catalog provider")
    manufacturer=data.get("device_manufacturer")
    model=data.get("device_model")
    if not all(isinstance(x,str) and 0<len(x)<=128 for x in (manufacturer,model)):
        raise ValueError("Missing device identity metadata")
    api=data.get("device_android_api")
    if type(api) is not int or not 29<=api<=100:
        raise ValueError("Invalid Android API level")
    rows=data.get("conversations")
    if not isinstance(rows,list) or len(rows)>1000:
        raise ValueError("Invalid conversation list")
    ids=set()
    for thread in rows:
        if not isinstance(thread,dict) or not isinstance(thread.get("thread_id"),str) or not THREAD.fullmatch(thread["thread_id"]):
            raise ValueError("Invalid conversation ID")
        if thread["thread_id"] in ids:
            raise ValueError("Duplicate conversation ID")
        ids.add(thread["thread_id"])
        people=thread.get("participants")
        if not isinstance(people,list) or len(people)>32:
            raise ValueError("Invalid participants")
        for person in people:
            if not isinstance(person,dict):raise ValueError("Invalid participant")
            number=person.get("address")
            name=person.get("display_name")
            if not isinstance(number,str) or not 0<len(number)<=256 or "\x00" in number:
                raise ValueError("Invalid address")
            if name is not None and (not isinstance(name,str) or len(name)>200 or "\x00" in name):
                raise ValueError("Invalid contact label")
    return data

def read_catalog(path,external_sha256=None):
    path=Path(path)
    if not path.is_file() or path.stat().st_size>MAX_CATALOG:
        raise ValueError("Catalog missing or exceeds size limit")
    raw=path.read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    if external_sha256 and digest!=external_sha256.lower():
        raise ValueError("Catalog SHA-256 mismatch")
    try:
        data=json.loads(raw.decode("utf-8-sig"),object_pairs_hook=no_duplicates)
    except (ValueError,UnicodeError) as ex:
        raise ValueError("Invalid catalog JSON") from ex
    validate_catalog(data)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError("Catalog changed during validation")
    return data,digest

def describe_thread(record):
    people=record["participants"]
    if not people:return "Participants not available (thread ID only)"
    names=[]
    for person in people:
        address=person["address"]
        label=person.get("display_name")
        names.append(f"{label} ({address})" if label else address)
    return ", ".join(names)

def make_request(catalog,catalog_sha256,selected_threads,recent_days,
                 include_sms,include_mms,include_binary):
    validate_catalog(catalog)
    if not isinstance(catalog_sha256,str) or not SHA.fullmatch(catalog_sha256):
        raise ValueError("Catalog SHA-256 missing")
    if type(recent_days) is not int or recent_days not in DAYS:
        raise ValueError("Unsupported date window")
    if type(include_sms) is not bool or type(include_mms) is not bool or not (include_sms or include_mms):
        raise ValueError("At least one message provider is required")
    if type(include_binary) is not bool or (include_binary and not include_mms):
        raise ValueError("Binary parts require MMS selection")
    if not isinstance(selected_threads,(list,tuple,set)) or len(selected_threads)<1 or len(selected_threads)>50:
        raise ValueError("Select 1–50 specific conversations")
    selected=[str(x) for x in selected_threads]
    if len(set(selected))!=len(selected):
        raise ValueError("Duplicate selected thread ID")
    known={row["thread_id"] for row in catalog["conversations"]}
    if any(x not in known for x in selected):
        raise ValueError("Selected thread was not present in catalog")
    return {
        "schema":REQUEST_SCHEMA,
        "request_id":str(uuid.uuid4()),
        "case_reference":catalog["case_reference"],
        "catalog_sha256":catalog_sha256,
        "device_manufacturer":catalog["device_manufacturer"],
        "device_model":catalog["device_model"],
        "device_android_api":catalog["device_android_api"],
        "created_workstation_utc":datetime.now(timezone.utc).isoformat(),
        "thread_ids":sorted(selected,key=int),
        "recent_days":recent_days,
        "sms_requested":include_sms,
        "mms_requested":include_mms,
        "mms_binary_payloads_requested":include_binary,
        "scope_note":"A selected SMS/MMS subset, not an RCS acquisition. Requires device-side review, consent and explicit save."
    }

def save_request(directory,request):
    directory=Path(directory)
    if not directory.is_dir():
        raise ValueError("Select an existing protected workstation case directory")
    if not isinstance(request,dict) or request.get("schema")!=REQUEST_SCHEMA:
        raise ValueError("Invalid request")
    path=directory/("neverklear-request-"+request["request_id"]+".json")
    content=json.dumps(request,indent=2,ensure_ascii=False).encode("utf-8")
    if len(content)>MAX_REQUEST:raise ValueError("Request too large")
    with open(path,"xb") as stream:
        stream.write(content)
        stream.flush()
        import os
        os.fsync(stream.fileno())
    return path,hashlib.sha256(content).hexdigest()

CATALOG_FILE=re.compile(r"^neverklear-catalog-[0-9]{13,20}\.json$")
REQUEST_FILE=re.compile(r"^neverklear-request-[0-9a-f-]{36}\.json$")
PHONE_DIRS=("/sdcard/Download","/sdcard/Documents")

def discover_phone_catalogs(serial,adb=None,runner=subprocess.run):
    """List only app-produced catalog filenames in public folders via authorized ADB."""
    from adb_bridge import adb_executable,list_devices
    adb=adb or adb_executable()
    if serial not in list_devices(adb,runner):
        raise RuntimeError("Selected Android device is unavailable or unauthorized")
    found=set()
    for directory in PHONE_DIRS:
        command="find "+directory+" -maxdepth 1 -type f -name 'neverklear-catalog-*.json' -print"
        result=runner([adb,"-s",serial,"shell",command],capture_output=True,text=True,
                      timeout=30,check=False)
        if result.returncode!=0:
            if directory.endswith("/Documents") and "no such file" in result.stderr.lower():
                continue
            raise RuntimeError("Catalog discovery failed in "+directory)
        for line in result.stdout.splitlines():
            path=line.strip()
            if path.startswith(directory+"/") and CATALOG_FILE.fullmatch(path[len(directory)+1:]):
                found.add(path)
    return sorted(found,key=lambda path:int(path.rsplit("/",1)[-1].rsplit("-",1)[-1][:-5]),reverse=True)

def pull_catalog(serial,remote,directory,adb=None,runner=subprocess.run):
    """Copy an explicitly chosen public catalog with phone/workstation hash checks."""
    from adb_bridge import adb_executable,list_devices,device_sha256,sha256_file
    if not any(remote.startswith(d+"/") and
               CATALOG_FILE.fullmatch(remote[len(d)+1:]) for d in PHONE_DIRS):
        raise ValueError("Selected phone catalog path is not supported")
    folder=Path(directory)
    if not folder.is_dir():raise ValueError("Select an existing workstation case folder")
    dst=folder/remote.rsplit("/",1)[-1]
    log=Path(str(dst)+".transfer.json")
    if dst.exists() or log.exists():raise FileExistsError("Catalog already imported")
    adb=adb or adb_executable()
    if serial not in list_devices(adb,runner):
        raise RuntimeError("Selected device is not authorized or connected")
    expected=device_sha256(serial,remote,adb,runner)
    partial=folder/("."+dst.name+".partial-"+uuid.uuid4().hex)
    outcome=runner([adb,"-s",serial,"pull",remote,str(partial)],
                   capture_output=True,text=True,timeout=900,check=False)
    if outcome.returncode!=0 or not partial.is_file():
        raise RuntimeError("Catalog ADB pull failed; inspect any partial file")
    parsed,digest=read_catalog(partial,expected)
    if sha256_file(partial)!=digest:raise ValueError("Catalog changed after parsing")
    os.link(partial,dst)
    if sha256_file(dst)!=digest:raise ValueError("Published catalog digest mismatch; quarantine")
    with open(log,"x",encoding="utf-8") as output:
        json.dump({"origin":"authorized ADB catalog transfer","phone_serial":serial,
                   "source_path":remote,"phone_sha256":expected,"local_sha256":digest,
                   "note":"Device-provided digest is not independent device attestation."},
                  output,indent=2)
        output.flush();os.fsync(output.fileno())
    try:partial.unlink()
    except OSError:pass
    return dst,parsed,digest

def push_request(serial,path,adb=None,runner=subprocess.run):
    """Push a chosen request JSON to public phone Downloads; no acquisition starts."""
    from adb_bridge import adb_executable,list_devices,device_sha256,sha256_file
    path=Path(path)
    if not path.is_file() or not REQUEST_FILE.fullmatch(path.name):
        raise ValueError("Expected a Neverklear request JSON")
    if path.stat().st_size>MAX_REQUEST:raise ValueError("Request too large")
    request=json.loads(path.read_text(encoding="utf-8"),object_pairs_hook=no_duplicates)
    if not isinstance(request,dict) or request.get("schema")!=REQUEST_SCHEMA:
        raise ValueError("Invalid request source")
    destination="/sdcard/Download/"+path.name
    adb=adb or adb_executable()
    if serial not in list_devices(adb,runner):
        raise RuntimeError("Selected device unavailable")
    # Phone may already have a same-named file. Do not overwrite it silently.
    probe=runner([adb,"-s",serial,"shell","test -e "+destination],capture_output=True,
                 text=True,timeout=20,check=False)
    if probe.returncode==0:
        raise FileExistsError("Request already exists on selected phone")
    if probe.returncode!=1:
        raise RuntimeError("Could not verify destination is unused")
    result=runner([adb,"-s",serial,"push",str(path),destination],
                  capture_output=True,text=True,timeout=120,check=False)
    if result.returncode!=0:raise RuntimeError("Request push failed")
    if device_sha256(serial,destination,adb,runner)!=sha256_file(path):
        raise ValueError("Phone request transfer SHA-256 did not match")
    return destination
