"""Offline import of separately acquired RCS interchange records.

NOT an RCS extractor, Google Messages API, or source attestation.
"""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import re

SCHEMA="neverklear.rcs.interchange.v1"
MAX_BYTES=50*1024*1024
MAX_RECORDS=20000
PATTERN=re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
HEX=re.compile(r"^[0-9a-fA-F]{64}$")
MIME=re.compile(r"^[A-Za-z0-9!#$&^_.+-]+/[A-Za-z0-9!#$&^_.+-]+$")

def _unique(pairs):
    obj={}
    for key,val in pairs:
        if key in obj:raise ValueError("Duplicate JSON key")
        obj[key]=val
    return obj

def _constant(value):
    raise ValueError("Invalid JSON constant")

def _string(value,field,maxlen=256,empty=False):
    if not isinstance(value,str) or len(value)>maxlen or "\x00" in value or (not empty and not value.strip()):
        raise ValueError("Invalid "+field)
    return value

def _utc_ms(value):
    s=_string(value,"UTC timestamp",40)
    try:
        parsed=datetime.fromisoformat(s.replace("Z","+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset().total_seconds()!=0:
            raise ValueError("RCS timestamps must have explicit UTC offset")
        result=int(parsed.timestamp()*1000)
        if result<0 or result>253402300799999:raise ValueError("UTC timestamp out of range")
        return result
    except (OverflowError,TypeError) as exc:
        raise ValueError("Invalid UTC timestamp") from exc

def import_rcs(path,external_digest=None):
    path=Path(path)
    if not path.is_file() or path.stat().st_size>MAX_BYTES:
        raise ValueError("RCS JSON missing or exceeds 50 MiB")
    raw=path.read_bytes()
    if len(raw)>MAX_BYTES:raise ValueError("RCS input changed size")
    digest=hashlib.sha256(raw).hexdigest()
    if external_digest is not None and digest!=external_digest.strip().lower():
        raise ValueError("RCS data differs from independent SHA-256")
    try:
        source=json.loads(raw.decode("utf-8-sig"),object_pairs_hook=_unique,parse_constant=_constant)
    except (UnicodeError,json.JSONDecodeError) as exc:
        raise ValueError("Invalid UTF-8 RCS JSON") from exc
    if not isinstance(source,dict) or source.get("schema")!=SCHEMA:
        raise ValueError("Unsupported RCS interchange schema")
    provenance=source.get("provenance")
    if not isinstance(provenance,dict) or provenance.get("method") not in (
            "authorized_manual_export","managed_enterprise_archive"):
        raise ValueError("RCS provenance method is missing or unsupported")
    _string(provenance.get("source_tool"),"source tool",160)
    _string(provenance.get("source_description"),"source description",1000)
    _utc_ms(provenance.get("acquired_utc"))
    rows=source.get("messages")
    if not isinstance(rows,list) or len(rows)>MAX_RECORDS:raise ValueError("RCS record limit exceeded")
    result=[]
    seen=set()
    for index,row in enumerate(rows):
        if not isinstance(row,dict):raise ValueError("Invalid RCS record")
        event=_string(row.get("event"),"event",32)
        if event not in ("message","edit","delete","reaction"):raise ValueError("Unknown event")
        direction=_string(row.get("direction"),"direction",16)
        if direction not in ("incoming","outgoing","unknown"):raise ValueError("Unknown direction")
        mid=_string(row.get("message_id"),"message_id",128)
        conversation=_string(row.get("conversation_id"),"conversation_id",128)
        if not PATTERN.fullmatch(mid) or not PATTERN.fullmatch(conversation):
            raise ValueError("Invalid event identifier")
        date=_utc_ms(row.get("timestamp_utc"))
        identity=(conversation,mid,event,date)
        if identity in seen:raise ValueError("Duplicate RCS event")
        seen.add(identity)
        sender=_string(row.get("sender",""),"sender",256,empty=True)
        participants=row.get("participants")
        if not isinstance(participants,list) or len(participants)>100:
            raise ValueError("Invalid RCS participants")
        participants=[_string(p,"participant") for p in participants]
        text=_string(row.get("text",""),"text",2*1024*1024,empty=True)
        attachments=row.get("attachments",[])
        if not isinstance(attachments,list) or len(attachments)>50:
            raise ValueError("Invalid RCS attachments")
        parts=[]
        for item in attachments:
            if not isinstance(item,dict):raise ValueError("Invalid RCS attachment item")
            filename=_string(item.get("filename"),"attachment filename")
            if "/" in filename or "\\" in filename or filename in (".",".."):
                raise ValueError("Attachment filename must be a basename")
            mime=_string(item.get("mime_type"),"attachment MIME",120)
            if not MIME.fullmatch(mime):raise ValueError("Invalid MIME")
            sha=item.get("sha256")
            if sha is not None and (not isinstance(sha,str) or not HEX.fullmatch(sha)):
                raise ValueError("Invalid claimed attachment digest")
            parts.append({"fn":filename,"ct":mime,"claimed_sha256":sha,
                          "payload_status":"external_unverified"})
        is_web="Neverklear Google Messages paired-browser capture" in str(
            provenance.get("source_tool",""))
        result.append({
            "_entry":"external-rcs/"+str(index),"source":"rcs_external_import",
            "source_protocol":("google_messages_web_unknown_transport" if is_web
                               else "externally_claimed_rcs_not_attested"),
            "timestamp_unit":"milliseconds","date":str(date),
            "thread_id":"rcs:"+conversation,"message_id":mid,"event":event,
            "direction_label":direction.capitalize(),"address":sender,
            "body":text,"_addresses":[{"address":p} for p in participants],
            "_parts":parts,"source_timestamp_utc":row["timestamp_utc"]
        })
    if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError("RCS input changed during import")
    manifest={
        "source_kind":"external_rcs_interchange","format_version":SCHEMA,
        "source_provenance_claims":provenance,"rcs_message_event_count":len(result),
        "sms_count":0,"mms_count":0,"entry_sha256":{},
        "case_reference":provenance.get("case_reference","external-unverified"),
        "source_capture_surface":("google_messages_web" if
            "Neverklear Google Messages paired-browser capture" in str(
                provenance.get("source_tool","")) else "third_party_interchange"),
        "conversation_label_unverified":provenance.get("conversation_label_unverified",""),
        "web_coverage":provenance.get("web_coverage",{}),
        "limitations":"Externally supplied; RCS protocol, completeness, identity and source authenticity NOT verified. Attachment digests are unverified claims."
    }
    return manifest,result,digest
