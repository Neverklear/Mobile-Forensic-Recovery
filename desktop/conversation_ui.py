"""Presentation helpers only. Never mutate original records or assert contact identity."""
from collections import defaultdict
from datetime import datetime,timezone
from html import escape
import re

def moment(record):
    val=record.get("date")
    if isinstance(val,bool) or not isinstance(val,(str,int)) or not re.fullmatch(r"[0-9]+",str(val)):
        return -1
    factor={"milliseconds":1,"seconds":1000}.get(record.get("timestamp_unit"))
    return -1 if factor is None else int(val)*factor

def utc(record):
    try:
        raw=moment(record)
        return datetime.fromtimestamp(raw/1000,timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC") if raw>=0 else "Unknown UTC"
    except (OSError,OverflowError,ValueError):
        return "Unknown UTC"

def labels_from_manifest(manifest):
    raw=manifest.get("contact_labels",{})
    if not isinstance(raw,dict) or len(raw)>200:return {}
    return {k:v for k,v in raw.items()
            if isinstance(k,str) and isinstance(v,str)
            and 0<len(k)<=256 and 0<len(v)<=200 and k!="insert-address-token"}

def phone_key(number):
    if not isinstance(number,str):return ""
    digits=re.sub(r"[^0-9]","",number)
    return digits[-10:] if len(digits) in (10,11) and (len(digits)==10 or digits.startswith("1")) else number.casefold()

def reference(number,labels):
    if not isinstance(number,str) or not number or number=="insert-address-token":return ""
    match=labels.get(number) if isinstance(labels,dict) else None
    if not match:
        normalized=phone_key(number)
        for raw,label in (labels or {}).items():
            if phone_key(raw)==normalized:
                match=label;break
    return str(match)+" ("+number+")" if match else number

def addresses(record):
    if record.get("_entry","").startswith("sms/"):
        return [record.get("address")] if isinstance(record.get("address"),str) else []
    if record.get("source")=="rcs_external_import":
        items=[a.get("address") for a in record.get("_addresses",[]) if isinstance(a,dict)]
        source=record.get("address")
        return ([source] if source else [])+items
    return [a["address"] for a in record.get("_addresses",[])
            if isinstance(a,dict) and isinstance(a.get("address"),str)
            and a["address"]!="insert-address-token"]

def protocol(record):
    if record.get("source_protocol")=="google_messages_web_unknown_transport":
        return "Messages web (RCS/SMS/MMS unknown)"
    if record.get("source")=="rcs_external_import":return "External chat (protocol unverified)"
    return "SMS" if record.get("_entry","").startswith("sms/") else "MMS/RCS provider"

def outgoing(record):
    if record.get("source")=="rcs_external_import":
        return record.get("direction_label")=="Outgoing"
    return str(record.get("type",record.get("msg_box",""))) in ("2","3","4","5","6")

def sender(record,labels=None):
    if outgoing(record):return "Device / outgoing"
    if protocol(record)=="SMS":return reference(record.get("address"),labels) or "Unresolved"
    if record.get("source")=="rcs_external_import":
        return reference(record.get("address"),labels) or "Unresolved (external)"
    for a in record.get("_addresses",[]):
        if isinstance(a,dict) and str(a.get("type"))=="137":
            return reference(a.get("address"),labels) or "Unresolved"
    return "Sender unresolved"

def message_text(record):
    if protocol(record)=="SMS" or record.get("source")=="rcs_external_import":
        return str(record.get("body") or "")
    lines=[]
    subject=record.get("sub")
    if isinstance(subject,str) and subject.strip():lines.append(subject.strip())
    for part in record.get("_parts",[]):
        if not isinstance(part,dict):continue
        mime=str(part.get("ct") or "").lower()
        if mime in ("text/plain","text/x-vcard") and isinstance(part.get("text"),str):
            text=part["text"].strip()
            if text:lines.append(text)
    return "\n".join(lines)

def summarize_threads(records,labels=None):
    by_thread=defaultdict(list)
    for row in records:by_thread[str(row.get("thread_id","?"))].append(row)
    result=[]
    for tid,entries in by_thread.items():
        participants={}
        for record in entries:
            for number in addresses(record):
                key=phone_key(number)
                if key and key not in participants:
                    participants[key]=reference(number,labels)
        names=list(participants.values())
        display=", ".join(names[:3]) or "Unresolved participant"
        if len(names)>3:display+=f" (+{len(names)-3} others)"
        result.append((tid,len(entries),max((moment(r) for r in entries),default=-1),display))
    return sorted(result,key=lambda r:(r[2],r[0]),reverse=True)

def preview(record,labels=None):
    head=f"{utc(record)}   {protocol(record)}   {sender(record,labels)}"
    content=message_text(record) or "(no plain-text body in exported source)"
    parts=[p for p in record.get("_parts",[])
           if isinstance(p,dict) and str(p.get("ct") or "").lower()
           not in ("text/plain","application/smil")]
    notes=(f"\nNon-text MMS / attachment parts: {len(parts)}" if parts else "")
    return head,content+notes+"\nSource record: "+str(record.get("_entry","unknown"))

def readable_report_parts(manifest,records,source_sha,labels=None,source_kind="sms_mms_zip"):
    esc=lambda text:escape(str(text),quote=True)
    warning=("Imported third-party RCS interchange; authenticity, RCS identity, "
             "attachment hashes and completeness have not been verified."
             if source_kind=="external_rcs_interchange" else
             "Android public SMS/MMS providers only; RCS-only conversations may be missing.")
    yield ("<!doctype html><html><head><meta charset='utf-8'>"
           "<title>Neverklear conversation review</title><style>"
           "body{font-family:system-ui,Arial,sans-serif;max-width:900px;margin:0 auto;padding:24px;"
           "background:#f5f7fa;color:#1d2730}h2{margin-top:32px;border-bottom:1px solid #bbb}"
           ".meta,.card{background:white;border:1px solid #d9e1e7;border-radius:10px;padding:15px;margin:12px 0}"
           ".card{break-inside:avoid}.out{border-left:5px solid #5b8db8}"
           ".in{border-left:5px solid #83a898}.time{font-size:12px;color:#54616b}"
           ".message{white-space:pre-wrap;overflow-wrap:anywhere}"
           "pre{white-space:pre-wrap;overflow-wrap:anywhere}"
           "</style></head><body><h1>Neverklear conversation review</h1>"
           "<section class='meta'><strong>Case:</strong> "+esc(manifest.get("case_reference","unknown"))
           +"<p>"+esc(warning)+"</p><p>Source SHA-256: "+esc(source_sha)+"</p>"
           "<p>Record count: "+str(len(records))+"</p><p>Saved names are unverified references.</p>"
           "<details><summary>Source metadata</summary><pre>"+
           esc({k:v for k,v in manifest.items() if k!="entry_sha256"})+
           "</pre></details></section>")
    by_thread=defaultdict(list)
    for r in records:by_thread[str(r.get("thread_id","?"))].append(r)
    for tid,count,_,title in summarize_threads(records,labels):
        yield "<h2>Conversation "+esc(tid)+" — "+esc(title)+" ("+str(count)+" records)</h2>"
        for r in sorted(by_thread[tid],key=moment):
            head,text=preview(r,labels)
            yield ("<article class='card "+("out" if outgoing(r) else "in")+
                   "'><div class='time'>"+esc(head)+"</div><p class='message'>"+
                   esc(text)+"</p></article>")
    yield "</body></html>"
