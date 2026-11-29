"""Offline GUI for explicitly selected Neverklear archives. Never extracts ZIP paths."""
import hashlib
import html
import json
import re
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile

MAX_TOTAL = 20 * 1024**3
MAX_JSON = 16 * 1024**2
MAX_ENTRIES = 300000

def hash_stream(stream):
    d = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        d.update(chunk)
    return d.hexdigest()

def read_json(z, name):
    if z.getinfo(name).file_size > MAX_JSON:
        raise ValueError("JSON entry exceeds viewer limit")
    value = json.loads(z.read(name))
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object")
    return value

def verify(path):
    with ZipFile(path) as z:
        infos = z.infolist()
        names = [i.filename for i in infos]
        if len(names) > MAX_ENTRIES or len(set(names)) != len(names):
            raise ValueError("Duplicate or excessive entries")
        if sum(i.file_size for i in infos) > MAX_TOTAL:
            raise ValueError("Archive exceeds viewer size limit")
        if any(not re.fullmatch(r"(?:manifest\.json|sms/[0-9]+\.json|mms/[0-9]+/(?:message\.json|addresses/[0-9]+\.json|parts/[0-9]+\.(?:json|bin)))",n) for n in names):
            raise ValueError("Unexpected entry path")
        manifest = read_json(z,"manifest.json")
        if manifest.get("format_version") != 1:
            raise ValueError("Unknown archive version")
        hashes = manifest.get("entry_sha256")
        if not isinstance(hashes,dict) or set(hashes) != set(names)-{"manifest.json"}:
            raise ValueError("Manifest entry inventory mismatch")
        for name,digest in hashes.items():
            with z.open(name) as stream:
                if hash_stream(stream) != digest:
                    raise ValueError("Entry hash mismatch")
        from collections import defaultdict
        children=defaultdict(list)
        for n in names:
            if "/parts/" in n or "/addresses/" in n:
                children[n.split("/",2)[0]+"/"+n.split("/",2)[1]+"/"].append(n)
        if sum(i.file_size for i in infos if i.filename.endswith(".json")) > 256*1024**2:
            raise ValueError("JSON metadata exceeds viewer memory budget")
        records=[]
        for n in names:
            if n.startswith("sms/") or n.endswith("/message.json"):
                j=read_json(z,n)
                j["_entry"]=n
                if n.startswith("mms/"):
                    prefix=n.rsplit("/",1)[0]+"/"
                    # Attachment bytes remain in ZIP; report only metadata and inline text.
                    j["_parts"]=[read_json(z,p) for p in children[prefix] if p.startswith(prefix+"parts/") and p.endswith(".json")]
                    j["_addresses"]=[read_json(z,p) for p in children[prefix] if p.startswith(prefix+"addresses/")]
                records.append(j)
        if sum(r["_entry"].startswith("sms/") for r in records)!=manifest.get("sms_count") or sum(r["_entry"].startswith("mms/") for r in records)!=manifest.get("mms_count"):
            raise ValueError("Message count mismatch")
        if sum("/parts/" in n and n.endswith(".json") for n in names)!=manifest.get("part_count") or sum("/addresses/" in n for n in names)!=manifest.get("address_count"):
            raise ValueError("Child count mismatch")
    with open(path,"rb") as stream:
        archive_hash=hash_stream(stream)
    return manifest,records,archive_hash

def time_key(record):
    try:
        raw=int(record["date"])
        return raw * (1000 if record.get("timestamp_unit")=="seconds" else 1)
    except (KeyError,ValueError,TypeError):
        return -1

def timestamp(record):
    if time_key(record)==-1:
        return "Unknown"
    try:
        return datetime.fromtimestamp(time_key(record)/1000, timezone.utc).isoformat()
    except (OverflowError,OSError,ValueError):
        return "Out of range"

def body(record):
    if record["_entry"].startswith("sms/"):
        return str(record.get("body") or "")
    return "\n".join([str(record.get("sub") or "")]+[str(p.get("text") or "") for p in record.get("_parts",[])])

def report(manifest,records,digest):
    esc=lambda v:html.escape(str(v),quote=True)
    rows=[]
    for r in sorted(records,key=time_key):
        participants=r.get("address",r.get("_addresses",[]))
        rows.append("<tr><td>"+esc(timestamp(r))+"</td><td>"+esc(r.get("thread_id","?"))+"</td><td>"+esc(participants)+"</td><td>"+esc(body(r))+"</td><td>"+esc(r["_entry"])+"</td></tr>")
    return ("<!doctype html><html><head><meta charset='utf-8'><title>Derived evidence report</title>"
            "<style>body{font-family:Arial,sans-serif;margin:24px}table{border-collapse:collapse;width:100%}td,th{border:1px solid #999;padding:6px;vertical-align:top;white-space:pre-wrap;overflow-wrap:anywhere}tr{break-inside:avoid}</style></head><body>"
            "<h1>Neverklear — derived logical export report</h1><p>Accessible records only. Not proof of completeness or admissibility. UTC is derived from raw device timestamps.</p>"
            "<p>Archive SHA-256: "+esc(digest)+"</p><pre>"+esc(json.dumps({k:v for k,v in manifest.items() if k!="entry_sha256"},indent=2))+"</pre>"
            "<table><thead><tr><th>UTC</th><th>Thread</th><th>Participants</th><th>Message / inline text</th><th>Source entry</th></tr></thead><tbody>"+"".join(rows)+"</tbody></table></body></html>")

def main():
    root=tk.Tk();root.title("Neverklear Mobile Forensic Recovery — alpha viewer");root.geometry("980x660")
    state={}
    status=tk.StringVar(value="Select an authorized local archive. Original is not modified.")
    ttk.Label(root,text="NEVERKLEAR  /  EVIDENCE REVIEW",font=("TkDefaultFont",18,"bold")).pack(padx=16,pady=12,anchor="w")
    bar=ttk.Frame(root);bar.pack(fill="x",padx=16)
    box=tk.Text(root,wrap="word");box.pack(fill="both",expand=True,padx=16,pady=12);box.config(state="disabled")
    def open_file():
        p=filedialog.askopenfilename(filetypes=[("Evidence ZIP","*.zip")])
        if not p:return
        state.clear();save.config(state="disabled");box.config(state="normal");box.delete("1.0","end");box.config(state="disabled")
        try:
            m,r,h=verify(p)
            state.update(manifest=m,records=r,digest=h)
            status.set("Entry hashes verified; completeness NOT verified. Records: "+str(len(r)))
            box.config(state="normal")
            box.insert("end",json.dumps({k:v for k,v in m.items() if k!="entry_sha256"},indent=2)+"\n\n")
            for rec in sorted(r,key=time_key):
                box.insert("end",timestamp(rec)+" | thread "+str(rec.get("thread_id","?"))+" | "+str(rec.get("address",rec.get("_addresses",[])))+"\n"+body(rec)+"\n\n")
            box.config(state="disabled");save.config(state="normal")
        except Exception as e:
            state.clear();status.set("Verification failed; do not rely on this archive.")
            messagebox.showerror("Cannot verify",type(e).__name__+": "+str(e))
    def save_report():
        if not state:return
        p=filedialog.asksaveasfilename(defaultextension=".html",filetypes=[("Derived HTML","*.html")])
        if p:
            try:
                with open(p,"x",encoding="utf-8") as f:f.write(report(state["manifest"],state["records"],state["digest"]))
                status.set("Derived report saved. Print to PDF if required.")
            except Exception as e:messagebox.showerror("Save failed",type(e).__name__)
    ttk.Button(bar,text="Open & verify ZIP",command=open_file).pack(side="left")
    save=ttk.Button(bar,text="Save derived HTML report",command=save_report,state="disabled");save.pack(side="left",padx=8)
    ttk.Label(root,textvariable=status,wraplength=900).pack(padx=16,pady=8,anchor="w")
    root.mainloop()

if __name__=="__main__":
    main()

