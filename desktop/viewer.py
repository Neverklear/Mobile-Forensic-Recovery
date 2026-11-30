"""Offline GUI for explicitly selected Neverklear archives. Never extracts ZIP paths."""
import hashlib
import html
import json
import re
import tkinter as tk
import threading
import queue
from tkinter import filedialog, messagebox, ttk
from datetime import datetime, timezone
from contact_labels import load_labels, annotations
from adb_bridge import (list_devices, discover_exports, pull_verified, sha256_file,
                        default_import_folder, destination_for_export)
from attachments import export_attachment
from rcs_import import import_rcs
from planner_ui import launch_planner
from conversation_ui import (labels_from_manifest,summarize_threads,preview,readable_report_parts)
import os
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
    def no_duplicates(pairs):
        result={}
        for key,value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key]=value
        return result
    def reject_constant(value):
        raise ValueError("Invalid JSON constant")
    value = json.loads(z.read(name), object_pairs_hook=no_duplicates, parse_constant=reject_constant)
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object")
    return value

def verify(path, expected_sha256=None):
    with open(path, 'rb') as stream:
        original_hash = hash_stream(stream)
        if expected_sha256 is not None and original_hash != expected_sha256.strip().lower():
            raise ValueError('Archive differs from external SHA-256')
        stream.seek(0)
        manifest, records = verify_zip(stream)
        stream.seek(0)
        if hash_stream(stream) != original_hash:
            raise ValueError('Archive changed during verification')
    return manifest, records, original_hash

def verify_zip(stream):
    with ZipFile(stream) as z:
        infos = z.infolist()
        names = [i.filename for i in infos]
        if len(names) > MAX_ENTRIES or len(set(names)) != len(names):
            raise ValueError("Duplicate or excessive entries")
        if any(i.file_size > 1024*1024 and (i.compress_size == 0 or i.file_size > i.compress_size * 500) for i in infos):
            raise ValueError("Potential ZIP decompression bomb")
        if any(i.flag_bits & 1 for i in infos):
            raise ValueError("Encrypted ZIP entry cannot be verified")
        if sum(i.file_size for i in infos) > MAX_TOTAL:
            raise ValueError("Archive exceeds viewer size limit")
        if any(not re.fullmatch(r"(?:manifest\.json|sms/[0-9]+\.json|mms/[0-9]+/(?:message\.json|addresses/[0-9]+\.json|parts/[0-9]+\.(?:json|bin)))",n) for n in names):
            raise ValueError("Unexpected entry path")
        manifest = read_json(z,"manifest.json")
        if type(manifest.get("format_version")) is not int or manifest["format_version"] != 1:
            raise ValueError("Unknown archive version")
        for field in ("sms_count","mms_count","part_count","address_count"):
            if type(manifest.get(field)) is not int or manifest[field]<0:
                raise ValueError("Invalid manifest count")
        hashes = manifest.get("entry_sha256")
        if not isinstance(hashes,dict) or set(hashes) != set(names)-{"manifest.json"}:
            raise ValueError("Manifest entry inventory mismatch")
        for name,digest in hashes.items():
            if not isinstance(digest,str) or not re.fullmatch(r'[0-9a-f]{64}',digest):
                raise ValueError('Malformed entry digest')
            with z.open(name) as entry_stream:
                if hash_stream(entry_stream) != digest:
                    raise ValueError("Entry hash mismatch")
        from collections import defaultdict
        children=defaultdict(list)
        for n in names:
            if "/parts/" in n or "/addresses/" in n:
                children[n.split("/",2)[0]+"/"+n.split("/",2)[1]+"/"].append(n)
        if sum(i.file_size for i in infos if i.filename.endswith(".json")) > 256*1024**2:
            raise ValueError("JSON metadata exceeds viewer memory budget")
        name_set=set(names)
        for prefix, entries in children.items():
            if prefix+"message.json" not in name_set:
                raise ValueError("Orphan MMS child")
            for n in entries:
                if n.endswith(".bin") and n[:-4]+".json" not in name_set:
                    raise ValueError("Orphan attachment")
                if "/parts/" in n and n.endswith(".json"):
                    part=read_json(z,n)
                    payload=part.get("payload_entry")
                    if part.get("payload_status")=="stream_copied":
                        if payload!=n[:-5]+".bin" or payload not in name_set:
                            raise ValueError("Missing or mismatched attachment")
                    elif n[:-5]+".bin" in name_set or payload is not None:
                        raise ValueError("Unexpected attachment")
        records=[]
        for n in names:
            if n.startswith("sms/") or n.endswith("/message.json"):
                j=read_json(z,n)
                if j.get("source") != ("sms" if n.startswith("sms/") else "mms"):
                    raise ValueError("Message source/type mismatch")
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
    return manifest,records

def time_key(record):
    try:
        unit=record.get("timestamp_unit")
        if unit not in ("seconds","milliseconds"):
            return -1
        value=record["date"]
        if type(value) is not int and not (isinstance(value,str) and re.fullmatch(r"-?[0-9]+",value)):
            return -1
        raw=int(value)
        return raw * (1000 if unit=="seconds" else 1)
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
    if record.get("source")=="rcs_external_import":
        return str(record.get("body") or "")
    if record["_entry"].startswith("sms/"):
        return str(record.get("body") or "")
    # SMIL is MMS presentation markup, not user-visible chat text.
    return "\n".join([str(record.get("sub") or "")]+[
        str(p.get("text") or "") for p in record.get("_parts",[])
        if str(p.get("ct","")).lower() in ("text/plain","text/x-vcard")])

def direction(record):
    if record.get("source")=="rcs_external_import":
        return str(record.get("direction_label","Unknown"))+" (externally asserted RCS)"
    field="type" if record["_entry"].startswith("sms/") else "msg_box"
    labels={"1":"Incoming","2":"Outgoing","3":"Draft","4":"Outbox"}
    if field=="type":
        labels.update({"5":"Failed","6":"Queued"})
    value=str(record.get(field,""))
    return labels.get(value,"Unknown ("+value+")")

def filter_records(records, query="", thread="", labels=None):
    query=query.casefold().strip()
    return [r for r in records if (not thread or str(r.get("thread_id",""))==thread)
            and (not query or query in (body(r)+" "+str(r.get("address",r.get("_addresses",[])))+" "+annotations(r,labels)).casefold())]

def page_records(records,page=0,size=100):
    if type(size) is not int or size<1:
        raise ValueError("Invalid page size")
    pages=max(1,(len(records)+size-1)//size)
    page=max(0,min(page,pages-1))
    start=page*size
    return records[start:start+size],page,pages

def attachments(record):
    items=[]
    for part in record.get("_parts",[]):
        mime=part.get("ct") or "unknown type"
        name=part.get("fn") or part.get("name") or "(unnamed)"
        status=part.get("payload_status") or "unknown"
        items.append(f"{name} | {mime} | {status} | {part.get('payload_entry') or 'no binary entry'}")
    return "\n".join(items)

def report_fragments(manifest,records,digest,scope="All records",total=None,labels=None,label_digest=None,external_verified=False):
    total=len(records) if total is None else total
    esc=lambda v:html.escape(str(v),quote=True)
    rcs=manifest.get("source_kind")=="external_rcs_interchange"
    yield ("<!doctype html><html><head><meta charset='utf-8'><title>Derived evidence report</title>"
           "<style>body{font-family:Arial,sans-serif;margin:24px}table{border-collapse:collapse;width:100%}"
           "td,th{border:1px solid #999;padding:6px;vertical-align:top;white-space:pre-wrap;overflow-wrap:anywhere}"
           "tr{break-inside:avoid}</style></head><body>"
           "<h1>Neverklear — derived logical export report</h1>"
           "<p>"+("External unverified RCS interchange; original source/authenticity NOT attested."
           if rcs else "Accessible SMS/MMS records only. Not proof of completeness or admissibility.")
           +" UTC is derived from raw source timestamps.</p>"
           "<p>Report generated UTC: "+esc(datetime.now(timezone.utc).isoformat())+"</p>"
           "<p>Report scope: "+esc(scope)+" — "+esc(len(records))+" of "+esc(total)+" records</p>"
           "<p>"+("Imported RCS source file SHA-256: " if rcs else "Archive SHA-256: ")+esc(digest)+"</p>"
           "<p>Independent archive digest: "+("matched" if external_verified else "not supplied; internal consistency only")+"</p>"
           "<p>External contact annotations (not verified identities). CSV SHA-256: "+esc(label_digest or "not supplied")+"</p>"
           "<pre>"+esc(json.dumps({k:v for k,v in manifest.items() if k!="entry_sha256"},indent=2))+"</pre>"
           "<table><thead><tr><th>UTC</th><th>Thread</th><th>Raw participants</th>"
           "<th>External labels (unverified)</th><th>Direction</th><th>Message / inline text</th>"
           "<th>Attachment inventory</th><th>Raw timestamp</th><th>Source entry</th>"
           "</tr></thead><tbody>")
    for r in sorted(records,key=time_key):
        participants=r.get("address",r.get("_addresses",[]))
        yield ("<tr><td>"+esc(timestamp(r))+"</td><td>"+esc(r.get("thread_id","?"))
               +"</td><td>"+esc(participants)+"</td><td>"+esc(annotations(r,labels))
               +"</td><td>"+esc(direction(r))+"</td><td>"+esc(body(r))
               +"</td><td>"+esc(attachments(r))+"</td><td>"+esc(r.get("date","unknown"))
               +" "+esc(r.get("timestamp_unit","unknown"))+"</td><td>"+esc(r["_entry"])+"</td></tr>")
    yield "</tbody></table></body></html>"


def report(manifest,records,digest,scope="All records",total=None,labels=None,label_digest=None,external_verified=False):
    return "".join(report_fragments(manifest,records,digest,scope,total,labels,label_digest,external_verified))


def write_report_file(path,manifest,records,digest,scope="All records",total=None,labels=None,
                      label_digest=None,external_verified=False,source_path=None):
    if source_path is not None and sha256_file(source_path)!=digest:
        raise ValueError("Source ZIP changed since verification")
    with open(path,"x",encoding="utf-8",newline="") as out:
        for piece in report_fragments(manifest,records,digest,scope,total,labels,label_digest,external_verified):
            out.write(piece)
        out.flush()
        os.fsync(out.fileno())
    if source_path is not None and sha256_file(source_path)!=digest:
        raise ValueError("Source ZIP changed during report generation; quarantine derived report")
    return sha256_file(path)


def main():
    root=tk.Tk()
    root.title("Neverklear Mobile Forensic Recovery — alpha viewer")
    root.geometry("1080x800")
    root.minsize(760,500)
    state={}
    discovered=queue.Queue()
    export_results=queue.Queue()
    usb_status=tk.StringVar(value="No ADB device selected.")
    page=0
    applied=("","")
    results=queue.Queue()
    status=tk.StringVar(value="Select an authorized local archive. Original is not modified.")
    expected=tk.StringVar()
    search=tk.StringVar()
    thread=tk.StringVar()
    connected_serial=tk.StringVar()
    remote_zip=tk.StringVar(value="")
    local_case_dir=tk.StringVar(value=str(default_import_folder()))
    selected_part=tk.StringVar()
    usb_approved=tk.BooleanVar(value=False)
    thread_options=[""]
    selected_conversation=""
    def combined_labels():
        embedded=labels_from_manifest(state.get("manifest",{}))
        embedded.update(state.get("labels") or {})
        return embedded
    ttk.Label(root,text="NEVERKLEAR  /  EVIDENCE REVIEW",font=("TkDefaultFont",18,"bold")).pack(padx=16,pady=12,anchor="w")
    bar=ttk.Frame(root);bar.pack(fill="x",padx=16)
    hashbar=ttk.Frame(root);hashbar.pack(fill="x",padx=16,pady=6)
    ttk.Label(hashbar,text="Independent source SHA-256 (optional; not needed for USB transfer)").pack(side="left")
    ttk.Entry(hashbar,textvariable=expected).pack(side="left",fill="x",expand=True,padx=8)
    filters=ttk.Frame(root);filters.pack(fill="x",padx=16,pady=6)
    ttk.Label(filters,text="Search message / participant").pack(side="left")
    ttk.Entry(filters,textvariable=search).pack(side="left",fill="x",expand=True,padx=8)
    ttk.Label(filters,text="Thread ID").pack(side="left")
    ttk.Entry(filters,textvariable=thread,width=12).pack(side="left",padx=8)
    notebook=ttk.Notebook(root)
    notebook.pack(fill="both",expand=True,padx=16,pady=8)
    conversations_tab=ttk.Frame(notebook)
    metadata_tab=ttk.Frame(notebook)
    notebook.add(conversations_tab,text="Conversations")
    notebook.add(metadata_tab,text="Evidence details / raw metadata")
    split=ttk.Panedwindow(conversations_tab,orient="horizontal")
    split.pack(fill="both",expand=True)
    left=ttk.Frame(split,width=310)
    right=ttk.Frame(split)
    split.add(left,weight=1);split.add(right,weight=3)
    ttk.Label(left,text="CONVERSATIONS",font=("TkDefaultFont",11,"bold")).pack(anchor="w")
    thread_list=tk.Listbox(left,width=44,exportselection=False,activestyle="none")
    sl=ttk.Scrollbar(left,orient="vertical",command=thread_list.yview)
    thread_list.configure(yscrollcommand=sl.set)
    sl.pack(side="right",fill="y");thread_list.pack(side="left",fill="both",expand=True)
    box=tk.Text(right,wrap="word",state="disabled")
    sb=ttk.Scrollbar(right,orient="vertical",command=box.yview)
    box.configure(yscrollcommand=sb.set)
    box.tag_configure("heading",font=("TkDefaultFont",10,"bold"))
    box.tag_configure("body",lmargin1=12,lmargin2=12,spacing3=10)
    sb.pack(side="right",fill="y");box.pack(side="left",fill="both",expand=True)
    meta=tk.Text(metadata_tab,wrap="word",state="disabled",font=("Consolas",10))
    meta_scroll=ttk.Scrollbar(metadata_tab,orient="vertical",command=meta.yview)
    meta.configure(yscrollcommand=meta_scroll.set)
    meta_scroll.pack(side="right",fill="y");meta.pack(side="left",fill="both",expand=True)
    def refresh_threads():
        nonlocal thread_options, selected_conversation
        thread_list.delete(0,"end")
        thread_list.insert("end","All captured conversations")
        thread_options=[""]
        if state:
            for tid,n,_,name in summarize_threads(state["records"],combined_labels()):
                thread_options.append(tid)
                display=name[:50]+("…" if len(name)>50 else "")
                thread_list.insert("end",f"{display}  [{n}]  #{tid}")
        if selected_conversation not in thread_options:
            selected_conversation=""
        pos=thread_options.index(selected_conversation)
        thread_list.selection_set(pos)
        thread_list.activate(pos)
    def refresh_meta():
        meta.config(state="normal");meta.delete("1.0","end")
        if state:
            metadata={k:v for k,v in state["manifest"].items() if k!="entry_sha256"}
            meta.insert("end",json.dumps(metadata,indent=2,ensure_ascii=False))
            meta.insert("end","\n\nEntry hash inventory verified separately (original source retained).")
        meta.config(state="disabled")
    def choose_thread(event=None):
        nonlocal selected_conversation,page
        selections=thread_list.curselection()
        if not selections:return
        selected_conversation=thread_options[selections[0]]
        page=0
        render()
    thread_list.bind("<<ListboxSelect>>",choose_thread)
    def render():
        nonlocal page
        previous.config(state="disabled");following.config(state="disabled")
        box.config(state="normal");box.delete("1.0","end")
        if state:
            selected=sorted(filter_records(state["records"],*applied,combined_labels()),key=time_key)
            if selected_conversation:
                selected=[r for r in selected if str(r.get("thread_id","?"))==selected_conversation]
            visible,page,pages=page_records(selected,page)
            previous.config(state="normal" if page>0 else "disabled")
            following.config(state="normal" if page+1<pages else "disabled")
            if not visible:
                box.insert("end","No matching messages. RCS-only history may not be available in this source.\n")
            for r in visible:
                heading,content=preview(r,combined_labels())
                box.insert("end",heading+"\n","heading")
                box.insert("end",content+"\n\n","body")
            if state.get("source_kind")=="external_rcs_interchange":
                status.set(f"External RCS JSON SHA-256: {state['digest']} • {len(selected)} records / {len(state['records'])} total • Source authenticity/RCS identity not attested.")
            else:
                status.set(f"ZIP SHA-256: {state['digest']} • ZIP entries verified • {len(selected)} matching / {len(state['records'])} SMS/MMS messages • Page {page+1}/{pages} • RCS/completeness unverified.")
        box.config(state="disabled")
    def apply_filters():
        nonlocal page,applied
        applied=(search.get(),thread.get().strip());page=0;render()
    def move_page(delta):
        nonlocal page
        page+=delta;render()

    def poll():
        try:
            outcome=results.get_nowait()
        except queue.Empty:
            root.after(100,poll)
            return
        opener.config(state="normal")
        rcs_opener.config(state="normal")
        usb_pull.config(state="normal")
        if isinstance(outcome,Exception):
            status.set("Verification or transfer failed. Do not rely on incomplete files.")
            usb_status.set("Transfer/verification failed; source phone ZIP unchanged.")
            messagebox.showerror("Cannot verify",type(outcome).__name__+": "+str(outcome))
        else:
            m,r,h,external_verified,source_path=outcome
            usb_status.set("Verified local archive: "+str(source_path))
            state.update(manifest=m,records=r,digest=h,external_verified=external_verified,source_path=source_path,source_kind=m.get("source_kind","sms_mms_zip"))
            refresh_threads()
            refresh_meta()
            part_entries=sorted(k for k in m.get("entry_sha256",{}) if k.endswith(".bin"))
            part_selector.configure(values=part_entries)
            selected_part.set(part_entries[0] if len(part_entries)==1 else "")
            part_button.config(state="normal" if part_entries else "disabled")
            apply_filters();save.config(state="normal");save_filtered.config(state="normal");readable_button.config(state="normal");label_button.config(state="normal");clear_button.config(state="normal")
    def open_file():
        p=filedialog.askopenfilename(filetypes=[("Evidence ZIP","*.zip")])
        if not p:return
        exp=expected.get().strip().lower()
        if exp and not re.fullmatch(r"[0-9a-f]{64}",exp):
            messagebox.showerror("Invalid SHA-256","Enter exactly 64 hexadecimal characters or leave blank.")
            return
        state.clear();refresh_threads();refresh_meta();part_button.config(state="disabled");selected_part.set("");part_selector.configure(values=[]);save.config(state="disabled");save_filtered.config(state="disabled");label_button.config(state="disabled");clear_button.config(state="disabled");render()
        opener.config(state="disabled");status.set("Verifying archive.")
        def worker():
            try:results.put((*verify(p,exp or None),bool(exp),p))
            except Exception as e:results.put(e)
        threading.Thread(target=worker,daemon=True).start()
        root.after(100,poll)
    def open_external_rcs():
        path=filedialog.askopenfilename(filetypes=[("Explicit RCS interchange JSON","*.json")])
        if not path:return
        claimed_digest=expected.get().strip().lower()
        if claimed_digest and not re.fullmatch(r"[0-9a-f]{64}",claimed_digest):
            messagebox.showerror("Invalid independent digest","Enter 64 hexadecimal characters or leave blank.")
            return
        if not messagebox.askyesno("External RCS data", "This opens a separately supplied RCS interchange, NOT a direct Google Messages acquisition. Source authenticity, RCS classification, and completeness remain unverified. Continue?"):
            return
        state.clear()
        refresh_threads();refresh_meta()
        part_button.config(state="disabled")
        selected_part.set("")
        part_selector.configure(values=[])
        save.config(state="disabled")
        save_filtered.config(state="disabled")
        label_button.config(state="disabled")
        clear_button.config(state="disabled")
        render()
        opener.config(state="disabled")
        rcs_opener.config(state="disabled")
        status.set("Validating external RCS interchange and original-file SHA-256...")
        def worker():
            try:results.put((*import_rcs(path,claimed_digest or None),bool(claimed_digest),path))
            except Exception as exc:results.put(exc)
        threading.Thread(target=worker,daemon=True).start()
        root.after(100,poll)

    def detect_usb_devices():
        usb_detect.config(state="disabled")
        remote_zip.set("")
        export_selector.configure(values=[])
        usb_status.set("Detecting connected, authorized Android devices...")
        def worker():
            try: discovered.put(list_devices())
            except Exception as exc: discovered.put(exc)
        threading.Thread(target=worker,daemon=True).start()
        def check():
            try: result=discovered.get_nowait()
            except queue.Empty:
                root.after(100,check)
                return
            usb_detect.config(state="normal")
            if isinstance(result,Exception):
                usb_status.set("ADB device detection failed: "+type(result).__name__)
                connected_serial.set("")
                device_selector.configure(values=[])
                return
            device_selector.configure(values=result)
            connected_serial.set(result[0] if len(result)==1 else "")
            usb_status.set(f"{len(result)} authorized device(s). Select the correct serial before transfer.")
            if len(result)==1:
                scan_phone_exports()
        root.after(100,check)


    def scan_phone_exports():
        serial=connected_serial.get()
        if not serial or serial not in device_selector["values"]:
            messagebox.showerror("Select device","Detect and select an authorized Android device first.")
            return
        remote_zip.set("")
        export_selector.configure(values=[])
        export_find.config(state="disabled")
        usb_status.set("Finding Neverklear exports in phone Download/Documents (no message contents read)...")
        def worker():
            try: export_results.put((serial, discover_exports(serial)))
            except Exception as ex: export_results.put((serial,ex))
        threading.Thread(target=worker,daemon=True).start()
        def check():
            try: origin,result=export_results.get_nowait()
            except queue.Empty:
                root.after(100,check)
                return
            export_find.config(state="normal")
            if origin!=connected_serial.get():
                usb_status.set("Device changed; scan the selected device again.")
                return
            if isinstance(result,Exception):
                usb_status.set("Phone export discovery failed: "+str(result))
                return
            export_selector.configure(values=result)
            usb_status.set(f"Found {len(result)} Neverklear export(s) on selected phone. Choose the correct ZIP; newest listed first.")
            # Intentionally no automatic selection or transfer.
        root.after(100,check)

    def choose_local_case_folder():
        initial=Path(local_case_dir.get()).expanduser()
        if not initial.is_dir():
            initial=initial.parent if initial.parent.is_dir() else Path.home()
        selected=filedialog.askdirectory(title="Choose protected local case folder",
                                         initialdir=str(initial),mustexist=True)
        if not selected:
            return
        directory=Path(selected).expanduser()
        if not directory.is_absolute() or not directory.is_dir():
            messagebox.showerror("Local folder required","Choose an existing workstation folder, not the phone's MTP location.")
            return
        local_case_dir.set(str(directory))
        usb_status.set("Workstation destination: "+str(directory)+
                       " (plaintext ZIP; protect the folder).")

    def retrieve_usb():
        if not usb_approved.get():
            messagebox.showerror("Authorization required","Confirm authorization for this particular device and transfer.")
            return
        serial=connected_serial.get()
        if not serial or serial not in device_selector["values"]:
            messagebox.showerror("Device required","Detect and select the authorized online device.")
            return
        remote=remote_zip.get().strip()
        if not remote:
            messagebox.showerror("Select export","Choose the exact phone ZIP from the discovered export list.")
            return
        if remote not in export_selector["values"]:
            messagebox.showerror("Unknown export","Select a discovered ZIP for this device; rescan if needed.")
            return
        exp=expected.get().strip().lower()
        if exp and not re.fullmatch(r"[0-9a-f]{64}",exp):
            messagebox.showerror("Invalid optional SHA-256","Enter 64 hex characters or leave blank to calculate automatically.")
            return
        try:
            dst=destination_for_export(local_case_dir.get(),remote)
            local_folder=Path(local_case_dir.get()).expanduser()
            # Only the dedicated local default may be created automatically.
            # Operator-chosen custom case folders must already exist.
            if local_folder==default_import_folder() and not local_folder.exists():
                local_folder.mkdir(parents=True,exist_ok=True)
            if not local_folder.is_dir():
                raise ValueError("Choose an existing protected workstation case folder")
            if dst.exists() or Path(str(dst)+".transfer.json").exists():
                raise FileExistsError("This export was already imported to the selected folder. Open that local ZIP or select a different case folder; evidence files will not be overwritten.")
        except (OSError,ValueError) as exc:
            messagebox.showerror("Local destination unavailable",str(exc))
            return
        state.clear();refresh_threads();refresh_meta();render()
        part_button.config(state="disabled");selected_part.set("");part_selector.configure(values=[])
        save.config(state="disabled");save_filtered.config(state="disabled")
        label_button.config(state="disabled");clear_button.config(state="disabled")
        opener.config(state="disabled");usb_pull.config(state="disabled")
        status.set("Reading phone ZIP SHA-256 and transferring to protected PC folder: "+str(dst))
        def worker():
            try: results.put((*pull_verified(serial,remote,dst,exp or None,verify),bool(exp),dst))
            except Exception as exc: results.put(exc)
        threading.Thread(target=worker,daemon=True).start()
        root.after(100,poll)

    def choose_labels():
        if not state:return
        p=filedialog.askopenfilename(filetypes=[("Contact label CSV","*.csv")])
        if not p:return
        try:
            labels,digest=load_labels(p)
            state.update(labels=labels,label_digest=digest)
            refresh_threads()
            apply_filters()
            status.set(f"Loaded {len(labels)} external contact annotations. Exact address matches only; identity not verified.")
        except Exception as ex:
            messagebox.showerror("Contact labels rejected",type(ex).__name__)
    def clear_labels():
        state.pop("labels",None);state.pop("label_digest",None);refresh_threads();apply_filters()
    attachment_results=queue.Queue()
    def poll_attachment():
        try: outcome=attachment_results.get_nowait()
        except queue.Empty:
            root.after(100,poll_attachment)
            return
        part_button.config(state="normal")
        if isinstance(outcome,Exception):
            status.set("Attachment not published. Inspect quarantined partial file, if any.")
            messagebox.showerror("Attachment export failed",type(outcome).__name__+": "+str(outcome))
        else:
            status.set("Verified derived attachment saved • SHA-256: "+outcome)

    def save_selected_part():
        if not state:return
        part=selected_part.get()
        hashes=state["manifest"].get("entry_sha256",{})
        if not part or part not in hashes or not part.endswith(".bin"):
            messagebox.showerror("Attachment required","Select an explicitly verified MMS binary entry.")
            return
        dst=filedialog.asksaveasfilename(defaultextension=".bin",filetypes=[("Raw verified attachment","*.bin")])
        if not dst:return
        archive=state["source_path"]
        root_digest=state["digest"]
        entry_digest=hashes[part]
        part_button.config(state="disabled")
        status.set("Extracting selected attachment with source and entry hash verification...")
        def worker():
            try: attachment_results.put(export_attachment(archive,part,dst,root_digest,entry_digest))
            except Exception as exc: attachment_results.put(exc)
        threading.Thread(target=worker,daemon=True).start()
        root.after(100,poll_attachment)

    def save_readable_report():
        if not state:return
        import queue as _queue
        directory=Path(local_case_dir.get())
        if not directory.is_dir():directory=Path.home()
        target=filedialog.asksaveasfilename(defaultextension=".html",
                  initialdir=str(directory),title="Save readable conversation HTML",
                  filetypes=[("Derived HTML","*.html")])
        if not target:return
        if os.path.exists(target):
            messagebox.showerror("No overwrite","Select an unused report filename.")
            return
        digest=state["digest"]
        source=state["source_path"]
        data=list(state["records"])
        manifest=dict(state["manifest"])
        labels=combined_labels()
        kind=state.get("source_kind","sms_mms_zip")
        status.set("Writing readable HTML report from verified local source...")
        def worker():
            try:
                if sha256_file(source)!=digest:
                    raise ValueError("Source changed before readable report generation")
                with open(target,"x",encoding="utf-8",newline="") as out:
                    for part in readable_report_parts(manifest,data,digest,labels,kind):
                        out.write(part)
                    out.flush();os.fsync(out.fileno())
                if sha256_file(source)!=digest:
                    raise ValueError("Original source changed; quarantine derived report")
                readable_results.put(sha256_file(target))
            except Exception as ex:readable_results.put(ex)
        threading.Thread(target=worker,daemon=True).start()
        root.after(100,poll_readable_report)
    readable_results=queue.Queue()
    def poll_readable_report():
        try:result=readable_results.get_nowait()
        except queue.Empty:
            root.after(100,poll_readable_report);return
        if isinstance(result,Exception):
            messagebox.showerror("Readable report error",str(result))
            status.set("Report failed; quarantine any partial output")
        else:
            status.set("Readable conversation HTML saved • SHA-256: "+result)
    report_results=queue.Queue()
    def poll_saved_report():
        try: result=report_results.get_nowait()
        except queue.Empty:
            root.after(100,poll_saved_report)
            return
        save.config(state="normal");save_filtered.config(state="normal")
        if isinstance(result,Exception):
            status.set("Report generation failed. Any partial output must be quarantined.")
            messagebox.showerror("Derived report not verified",type(result).__name__+": "+str(result))
        else:
            status.set("Report saved with SHA-256: "+result+" • Print to PDF if required.")

    def save_report(filtered=False):
        if not state:return
        p=filedialog.asksaveasfilename(defaultextension=".html",filetypes=[("Derived HTML","*.html")])
        if not p:return
        current_records=state["records"]
        scope="All records"
        if filtered:
            query,tid=applied
            current_records=filter_records(current_records,query,tid,state.get("labels"))
            scope=f"Filtered subset: text={query!r}; thread={tid!r}"
        args=(p,state["manifest"],current_records,state["digest"],scope,
              len(state["records"]),state.get("labels"),state.get("label_digest"),
              state.get("external_verified",False),state.get("source_path"))
        save.config(state="disabled");save_filtered.config(state="disabled")
        status.set("Writing verified derived report in the background...")
        def worker():
            try: report_results.put(write_report_file(*args))
            except Exception as exc: report_results.put(exc)
        threading.Thread(target=worker,daemon=True).start()
        root.after(100,poll_saved_report)
    opener=ttk.Button(bar,text="Open & verify SMS/MMS ZIP",command=open_file);opener.pack(side="left")
    ttk.Button(bar,text="Plan selective acquisition",command=lambda:launch_planner(
        root,connected_serial.get(),local_case_dir.get())).pack(side="left",padx=8)
    rcs_opener=ttk.Button(bar,text="Import external RCS JSON",command=open_external_rcs)
    rcs_opener.pack(side="left",padx=8)
    save=ttk.Button(bar,text="Save full HTML report",command=save_report,state="disabled");save.pack(side="left",padx=8)
    save_filtered=ttk.Button(bar,text="Save filtered report",command=lambda:save_report(True),state="disabled");save_filtered.pack(side="left")
    readable_button=ttk.Button(bar,text="Save conversation HTML",command=save_readable_report,state="disabled")
    readable_button.pack(side="left",padx=8)
    ttk.Button(filters,text="Apply filter",command=apply_filters).pack(side="left")
    navigation=ttk.Frame(root);navigation.pack(fill="x",padx=16)
    previous=ttk.Button(navigation,text="Previous page",command=lambda:move_page(-1),state="disabled");previous.pack(side="left")
    following=ttk.Button(navigation,text="Next page",command=lambda:move_page(1),state="disabled");following.pack(side="left",padx=8)
    label_bar=ttk.Frame(root);label_bar.pack(fill="x",padx=16)
    label_button=ttk.Button(label_bar,text="Load contact labels CSV",command=choose_labels,state="disabled");label_button.pack(side="left")
    clear_button=ttk.Button(label_bar,text="Clear labels",command=clear_labels,state="disabled");clear_button.pack(side="left",padx=8)
    attachment_bar=ttk.Frame(root);attachment_bar.pack(fill="x",padx=16,pady=4)
    ttk.Label(attachment_bar,text="MMS attachment").pack(side="left")
    part_selector=ttk.Combobox(attachment_bar,textvariable=selected_part,state="readonly",width=52,values=[])
    part_selector.pack(side="left",fill="x",expand=True,padx=8)
    part_button=ttk.Button(attachment_bar,text="Save verified attachment",command=save_selected_part,state="disabled")
    part_button.pack(side="left")
    usb=ttk.LabelFrame(root,text="USB / ADB — authorized export transfer only",padding=8)
    usb.pack(fill="x",padx=16,pady=6)
    usbrow=ttk.Frame(usb);usbrow.pack(fill="x")
    usb_detect=ttk.Button(usbrow,text="Detect devices",command=detect_usb_devices);usb_detect.pack(side="left")
    device_selector=ttk.Combobox(usbrow,textvariable=connected_serial,state="readonly",width=26,values=[])
    device_selector.pack(side="left",padx=8)
    export_find=ttk.Button(usbrow,text="Find exports",command=scan_phone_exports)
    export_find.pack(side="left",padx=6)
    ttk.Label(usbrow,text="Phone export").pack(side="left")
    export_selector=ttk.Combobox(usbrow,textvariable=remote_zip,state="readonly",values=[],width=50)
    export_selector.pack(side="left",fill="x",expand=True,padx=8)
    device_selector.bind("<<ComboboxSelected>>",lambda event: scan_phone_exports())
    localrow=ttk.Frame(usb);localrow.pack(fill="x",pady=4)
    ttk.Label(localrow,text="Save on PC").pack(side="left")
    ttk.Entry(localrow,textvariable=local_case_dir,state="readonly").pack(
        side="left",fill="x",expand=True,padx=8)
    ttk.Button(localrow,text="Choose PC case folder",command=choose_local_case_folder).pack(side="left")
    ttk.Label(usb,text="Plaintext evidence: use an access-controlled / encrypted local case folder.",
              foreground="#7d5a00").pack(anchor="w")
    usbrow2=ttk.Frame(usb);usbrow2.pack(fill="x",pady=4)
    ttk.Checkbutton(usbrow2,text="I confirm authorization to transfer this ZIP from this device",variable=usb_approved).pack(side="left")
    usb_pull=ttk.Button(usbrow2,text="Pull & verify ZIP",command=retrieve_usb);usb_pull.pack(side="right")
    ttk.Label(usb,textvariable=usb_status).pack(anchor="w")
    ttk.Label(root,textvariable=status,wraplength=1000).pack(padx=16,pady=8,anchor="w")
    root.mainloop()

if __name__=="__main__":
    import sys
    if "--classic" in sys.argv:
        main()
    else:
        from quick_acquire import main as quick_main
        quick_main()
