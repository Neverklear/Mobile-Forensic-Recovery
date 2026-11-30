"""Single-window USB forensic alpha: connect, scope, choose, acquire, PDF."""
import json
import os
from pathlib import Path
import queue
import subprocess
import threading
import time
import tkinter as tk
from tkinter import filedialog,messagebox,ttk
import uuid
from datetime import datetime,timezone,date,timedelta

import usb_bridge
from adb_bridge import default_import_folder
from conversation_ui import (labels_from_manifest,summarize_threads,preview,moment)
from viewer import verify
from pdf_report import export_pdf
from rcs_import import import_rcs
from web_rcs import WebRcsSession

DAYS={"Last 7 days":7,"Last 30 days":30,"Last 90 days":90,
      "Last 365 days":365,"All available dates":0}

def main():
    window=tk.Tk()
    window.title("NEVERKLEAR | Mobile Forensic Recovery — USB acquisition")
    window.geometry("1180x800")
    window.minsize(950,660)
    status=tk.StringVar(value="Connect an authorized Android phone. Initial SMS/Contacts permission and USB trust are approved once on the phone.")
    serial=tk.StringVar()
    case=tk.StringVar(value="LAB-USB")
    days=tk.StringVar(value="Last 7 days")
    from_date=tk.StringVar()
    through_date=tk.StringVar()
    loaded_scope=None
    sms=tk.BooleanVar(value=True)
    mms=tk.BooleanVar(value=True)
    media=tk.BooleanVar(value=False)
    authorization=tk.BooleanVar(value=False)
    search=tk.StringVar()
    directory=tk.StringVar(value=str(default_import_folder()))
    events=queue.Queue()
    loaded_catalog={}
    selected=set()
    archive=None
    source_hash=None
    manifest={}
    acquired=[]
    current_job=None
    working=False
    web_session=None
    web_case_id=None
    rowids={}
    ttk.Label(window,text="NEVERKLEAR  /  MOBILE ACQUISITION",
              font=("TkDefaultFont",17,"bold")).pack(anchor="w",padx=16,pady=(14,3))
    ttk.Label(window,text="USB-connected companion • SMS/MMS providers only • "
              "RCS-only conversation history is not included",
              foreground="#555555").pack(anchor="w",padx=16,pady=(0,8))
    connection=ttk.LabelFrame(window,text="1  ·  Connected phone and case",padding=8)
    connection.pack(fill="x",padx=16,pady=4)
    upper=ttk.Frame(connection);upper.pack(fill="x")
    ttk.Label(upper,text="Phone").pack(side="left")
    device=ttk.Combobox(upper,textvariable=serial,state="readonly",width=28,values=[])
    device.pack(side="left",padx=8)
    ttk.Button(upper,text="Detect / refresh",command=lambda:detect()).pack(side="left",padx=3)
    ttk.Button(upper,text="Open phone permissions",command=lambda:open_phone()).pack(side="left",padx=3)
    ttk.Label(upper,text="Case / ticket ID").pack(side="left",padx=(24,3))
    ttk.Entry(upper,textvariable=case,width=22).pack(side="left",padx=4)
    scope=ttk.LabelFrame(window,text="2  ·  Date range and message types",padding=8)
    scope.pack(fill="x",padx=16,pady=4)
    line=ttk.Frame(scope);line.pack(fill="x")
    ttk.Label(line,text="Read").pack(side="left")
    ttk.Combobox(line,textvariable=days,state="readonly",values=list(DAYS),width=23).pack(side="left",padx=7)
    ttk.Checkbutton(line,text="SMS",variable=sms).pack(side="left",padx=11)
    ttk.Checkbutton(line,text="MMS",variable=mms).pack(side="left",padx=11)
    ttk.Checkbutton(line,text="Include MMS photos/videos (can be several GB)",
                   variable=media).pack(side="left",padx=11)
    load_button=ttk.Button(line,text="Load conversations and contacts",
                           command=lambda:load_catalog())
    load_button.pack(side="right")
    exact=ttk.Frame(scope);exact.pack(fill="x",pady=(7,0))
    ttk.Label(exact,text="Or exact local dates — From (YYYY-MM-DD)").pack(side="left")
    ttk.Entry(exact,textvariable=from_date,width=13).pack(side="left",padx=(6,12))
    ttk.Label(exact,text="Through (YYYY-MM-DD)").pack(side="left")
    ttk.Entry(exact,textvariable=through_date,width=13).pack(side="left",padx=6)
    ttk.Label(exact,text="Leave both blank to use the preset; inclusive dates use this PC's time zone.").pack(side="left",padx=12)
    browser=ttk.LabelFrame(window,text="3  ·  Choose conversations to acquire",padding=8)
    browser.pack(fill="both",expand=True,padx=16,pady=5)
    searchline=ttk.Frame(browser);searchline.pack(fill="x")
    ttk.Label(searchline,text="Search contacts, phone numbers or previews").pack(side="left")
    ttk.Entry(searchline,textvariable=search).pack(side="left",fill="x",expand=True,padx=8)
    count=tk.StringVar(value="0 selected")
    ttk.Label(searchline,textvariable=count).pack(side="right",padx=10)
    tablewrap=ttk.Frame(browser);tablewrap.pack(fill="both",expand=True,pady=6)
    columns=("check","contacts","sms","mms","latest","preview")
    table=ttk.Treeview(tablewrap,columns=columns,show="headings",selectmode="browse")
    for col,label,width in [
        ("check","Select",64),("contacts","Contacts / conversation",270),
        ("sms","SMS",60),("mms","MMS",60),("latest","Latest message UTC",170),
        ("preview","Latest available preview",330)]:
        table.heading(col,text=label)
        table.column(col,width=width,stretch=col in ("contacts","preview"),
                     anchor="center" if col in ("check","sms","mms") else "w")
    scroll=ttk.Scrollbar(tablewrap,orient="vertical",command=table.yview)
    table.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y")
    table.pack(side="left",fill="both",expand=True)
    def label(row):
        people=row.get("participants",[])
        names=[]
        for person in people[:4]:
            if not isinstance(person,dict):continue
            phone=str(person.get("address") or "")
            saved=person.get("name")
            names.append((str(saved)+" ("+phone+")") if saved else phone)
        value=", ".join(names) or "Participants unresolved"
        if len(people)>4:value+=" (+more)"
        return value
    def display_rows(*_):
        table.delete(*table.get_children())
        rowids.clear()
        term=search.get().casefold().strip()
        for row in loaded_catalog.get("conversations",[]):
            tid=row["thread_id"]
            summary=label(row)
            preview_text=str(row.get("preview") or "")
            if term and term not in (tid+" "+summary+" "+preview_text).casefold():continue
            values=("☑" if tid in selected else "☐",summary,
                    row.get("sms_count",0),row.get("mms_count",0),
                    str(row.get("last_utc",""))[:19],preview_text[:140])
            table.insert("","end",iid=tid,values=values)
            rowids[tid]=row
        count.set(f"{len(selected)} selected • {len(loaded_catalog.get('conversations',[]))} available")
    search.trace_add("write",display_rows)
    def toggle(_=None):
        iid=table.focus()
        if not iid:return
        if iid in selected:selected.remove(iid)
        elif len(selected)<50:selected.add(iid)
        else:
            messagebox.showerror("Selection limit","The alpha acquisition supports up to 50 conversations.")
            return
        table.set(iid,"check","☑" if iid in selected else "☐")
        count.set(f"{len(selected)} selected • {len(loaded_catalog.get('conversations',[]))} available")
    table.bind("<Double-1>",toggle)
    table.bind("<Return>",toggle)
    actions=ttk.Frame(browser);actions.pack(fill="x")
    ttk.Label(actions,text="Double-click a conversation to select or deselect.").pack(side="left")
    ttk.Button(actions,text="Clear selection",
               command=lambda:(selected.clear(),display_rows())).pack(side="right")
    ttk.Button(actions,text="Select first 50",
               command=lambda:(selected.update([r["thread_id"] for r in
                  loaded_catalog.get("conversations",[])[:50]]),display_rows())).pack(side="right",padx=8)
    acquisition=ttk.LabelFrame(window,text="4  ·  Acquire, verify, and export",padding=8)
    acquisition.pack(fill="both",expand=True,padx=16,pady=5)
    buttons=ttk.Frame(acquisition);buttons.pack(fill="x")
    ttk.Checkbutton(buttons,text="I confirm authorization for these selected conversations",
                    variable=authorization).pack(side="left")
    start_button=ttk.Button(buttons,text="Acquire selected",command=lambda:acquire())
    start_button.pack(side="right",padx=3)
    ttk.Button(buttons,text="Cancel acquisition",command=lambda:cancel()).pack(side="right",padx=3)
    pdf_button=ttk.Button(buttons,text="Export verified conversations to PDF",
                   command=lambda:save_pdf(),state="disabled")
    pdf_button.pack(side="right",padx=9)
    ttk.Button(buttons,text="Open prior verified ZIP",command=lambda:open_prior()).pack(side="right",padx=7)
    ttk.Button(buttons,text="Import authorized RCS JSON",command=lambda:open_rcs()).pack(side="right",padx=7)
    ttk.Button(buttons,text="Open case folder",command=lambda:open_folder()).pack(side="right",padx=7)
    webrow=ttk.Frame(acquisition);webrow.pack(fill="x",pady=4)
    ttk.Label(webrow,text="Missing RCS chats? Use paired Google Messages web (transport unverified)").pack(side="left")
    ttk.Button(webrow,text="Open paired browser",command=lambda:open_messages_web()).pack(side="left",padx=6)
    ttk.Button(webrow,text="Capture opened chat",command=lambda:capture_messages_web()).pack(side="left",padx=4)
    ttk.Button(webrow,text="Close browser",command=lambda:close_messages_web()).pack(side="left")
    bottom=ttk.Panedwindow(acquisition,orient="horizontal")
    bottom.pack(fill="both",expand=True,pady=5)
    conversations=tk.Listbox(bottom,width=38,exportselection=False)
    transcript=tk.Text(bottom,wrap="word",state="disabled")
    transcript.tag_configure("head",font=("TkDefaultFont",10,"bold"))
    bottom.add(conversations,weight=1);bottom.add(transcript,weight=3)
    visible_threads=[]
    def show_thread(_=None):
        choice=conversations.curselection()
        if not choice:return
        tid=visible_threads[choice[0]]
        from conversation_ui import utc
        labels=labels_from_manifest(manifest)
        transcript.configure(state="normal");transcript.delete("1.0","end")
        messages=sorted((r for r in acquired if str(r.get("thread_id","?"))==tid),
                        key=moment)
        for row in messages[:1000]:
            header,text=preview(row,labels)
            transcript.insert("end",header+"\n","head")
            transcript.insert("end",text+"\n\n")
        if len(messages)>1000:
            transcript.insert("end",f"\nPreview limited to 1,000 of {len(messages)} records. PDF includes all.\n")
        transcript.configure(state="disabled")
    conversations.bind("<<ListboxSelect>>",show_thread)
    ttk.Label(window,textvariable=status,wraplength=1130).pack(anchor="w",padx=16,pady=8)

    def serial_required():
        value=serial.get()
        if not value:raise ValueError("Connect and detect an authorized Android device")
        return value
    def folder():
        path=Path(directory.get()).expanduser()
        if path==default_import_folder() and not path.is_dir():
            path.mkdir(parents=True,exist_ok=True)
        if not path.is_dir():raise ValueError("Protected case storage folder unavailable")
        return path
    def emit(kind,value):
        events.put((kind,value))
    def background(task):
        nonlocal working
        if working:return
        working=True
        load_button.configure(state="disabled")
        start_button.configure(state="disabled")
        def runner():
            try:task()
            except Exception as ex:emit("error",ex)
            finally:emit("idle",None)
        threading.Thread(target=runner,daemon=True).start()
    def detect():
        def work():
            phones=usb_bridge.available()
            emit("devices",phones)
        background(work)
    def open_phone():
        try:
            value=serial_required()
            process=subprocess.run(["adb","-s",value,"shell","am","start","-W",
              "-n","com.neverklear.mobileforensics/.MainActivity"],
              capture_output=True,text=True,timeout=25,check=False)
            if process.returncode:raise RuntimeError(process.stderr or process.stdout)
            status.set("Phone companion opened. Grant SMS/Contacts permissions and enable the trusted USB desktop switch once, if needed.")
        except Exception as exc:messagebox.showerror("Phone companion",str(exc))
    def range_scope():
        start_text=from_date.get().strip();end_text=through_date.get().strip()
        if bool(start_text)!=bool(end_text):
            raise ValueError("Enter both exact From and Through dates, or leave both blank")
        if start_text:
            try:
                beginning=date.fromisoformat(start_text)
                ending=date.fromisoformat(end_text)
            except ValueError as exc:
                raise ValueError("Dates must be YYYY-MM-DD") from exc
            if ending<beginning:raise ValueError("Through date must not precede From date")
            start=int(datetime.combine(beginning,datetime.min.time()).astimezone().timestamp()*1000)
            exclusive=int(datetime.combine(ending+timedelta(days=1),datetime.min.time()).astimezone().timestamp()*1000)
            return {"days":0,"start_ms":start,"end_ms":exclusive}
        return {"days":DAYS[days.get()]}
    def load_catalog():
        nonlocal loaded_scope
        try:
            value=serial_required()
            chosen_range=range_scope()
            sms_enabled=sms.get()
            mms_enabled=mms.get()
            opts=usb_bridge.options(sms=sms_enabled,mms=mms_enabled,
                        media=media.get(),case=case.get(),**chosen_range)
            destination_folder=folder()
        except Exception as exc:
            messagebox.showerror("Scope error",str(exc));return
        selected.clear();display_rows()
        loaded_scope=None
        status.set("Reading selected-date SMS/MMS catalog and saved contact references directly from the phone...")
        def work():
            usb_bridge.call(value,"ping")
            result,digest,raw=usb_bridge.catalog(value,opts)
            dest=destination_folder/("neverklear-usb-catalog-"+uuid.uuid4().hex+".json")
            with open(dest,"xb") as output:
                output.write(raw);output.flush();os.fsync(output.fileno())
            emit("catalog",(result,digest,(chosen_range,sms_enabled,mms_enabled)))
        background(work)
    def acquire():
        try:
            if not authorization.get():
                raise ValueError("Confirm authorization for the selected conversations")
            if not loaded_catalog:
                raise ValueError("Load conversations first")
            value=serial_required()
            ids=sorted(selected,key=int)
            chosen_range=range_scope()
            if loaded_scope!=(chosen_range,sms.get(),mms.get()):
                raise ValueError("The date or message source selection changed; reload conversations first")
            config=usb_bridge.options(sms=sms.get(),mms=mms.get(),
                                     media=media.get(),threads=ids,case=case.get(),
                                     **chosen_range)
            known={r["thread_id"] for r in loaded_catalog["conversations"]}
            if not set(ids).issubset(known):
                raise ValueError("Selection changed; refresh conversations")
            destination_folder=folder()
        except Exception as exc:
            messagebox.showerror("Cannot acquire",str(exc));return
        status.set("Requesting selected messages from the phone. The phone never writes an MTP catalog/request file.")
        def work():
            job=usb_bridge.acquire(value,config)
            emit("job",job)
            deadline=time.monotonic()+3600
            while time.monotonic()<deadline:
                result=usb_bridge.progress(value,job)
                state=result["state"]
                if state=="running":
                    emit("progress",(result.get("phase","Acquiring"),
                        result.get("sms",0),result.get("mms",0),result.get("parts",0)))
                    time.sleep(1.5)
                    continue
                if state=="error":raise RuntimeError("Phone export failed: "+str(result.get("message","unknown error")))
                emit("status","Reading SHA-256-verified private ZIP from phone directly over USB...")
                out=usb_bridge.receive(value,result["filename"],result["sha256"],
                                       destination_folder,verify)
                emit("acquired",out)
                return
            raise TimeoutError("Phone acquisition exceeded one hour; inspect phone and use Cancel if needed.")
        background(work)
    def cancel():
        try:device_serial=serial_required()
        except Exception as exc:messagebox.showerror("Phone needed",str(exc));return
        def worker():
            try:
                usb_bridge.cancel(device_serial)
                emit("status","Cancellation requested. Incomplete exports are not valid evidence.")
            except Exception as exc:emit("error",exc)
        threading.Thread(target=worker,daemon=True).start()
    def present(path,meta,rows,digest):
        nonlocal archive,source_hash,manifest,acquired
        archive=Path(path);source_hash=digest;manifest=meta;acquired=rows
        conversations.delete(0,"end");visible_threads.clear()
        labels=labels_from_manifest(meta)
        for tid,n,_,name in summarize_threads(rows,labels):
            visible_threads.append(tid)
            if meta.get("source_capture_surface")=="google_messages_web":
                name=str(meta.get("conversation_label_unverified") or name)
            conversations.insert("end",name[:40]+f" [{n}]")
        if visible_threads:
            conversations.selection_set(0)
            show_thread()
        pdf_button.configure(state="normal")
        if meta.get("source_kind")=="external_rcs_interchange":
            status.set(f"Imported {len(rows)} external Google Messages / chat records from {path}. "
                       f"Input JSON SHA-256: {digest}. Source authenticity and RCS classification NOT verified.")
        else:
            status.set(f"Verified {len(rows)} accessible SMS/MMS records. Evidence ZIP: {path}. "
                       f"SHA-256: {digest}. Review, then export PDF.")
    def open_messages_web():
        nonlocal web_session,web_case_id
        if web_session is not None:
            status.set("Browser already opened for case "+str(web_case_id))
            return
        try:
            selected_case=case.get().strip()
            folder()
            web_session=WebRcsSession(lambda kind,value:emit(kind,value),selected_case)
            web_case_id=selected_case
            status.set("Opening case-specific Google Messages web profile. Pair once if prompted, then open your authorized chat.")
        except Exception as exc:
            web_session=None;web_case_id=None
            messagebox.showerror("Messages web",str(exc))
    def capture_messages_web():
        if not authorization.get():
            messagebox.showerror("Authorization required","Confirm authorization for the selected chat.")
            return
        if web_session is None:
            messagebox.showerror("Browser required","Open paired browser first.")
            return
        if case.get().strip()!=web_case_id:
            messagebox.showerror("Case changed","Close the existing browser before changing the case.")
            return
        try:
            selected_range=range_scope()
            start=selected_range.get("start_ms")
            if start is None and selected_range["days"]>0:
                start=int(datetime.now(timezone.utc).timestamp()*1000)-selected_range["days"]*86400000
            opts={"since_ms":start,"until_ms":selected_range.get("end_ms"),"max_clicks":80}
            destination=folder()
            if not messagebox.askyesno("Web capture limitations",
                  "Capture the opened Google Messages web chat with bounded older-message loading? "
                  "This does not establish which messages are RCS vs SMS/MMS, source authenticity, "
                  "historical completeness, or media attachment bytes."):
                return
            web_session.capture(opts,destination)
            status.set("Capturing the opened Google Messages web conversation within selected dates...")
        except Exception as exc:
            messagebox.showerror("Web capture",str(exc))
    def close_messages_web():
        nonlocal web_session,web_case_id
        if web_session is not None:web_session.close()
        web_session=None;web_case_id=None
        status.set("Browser closing; the per-case Google pairing profile remains locally saved.")
    def open_folder():
        try:
            path=folder()
            if os.name=="nt":os.startfile(str(path))
            else:subprocess.Popen(["xdg-open",str(path)])
        except Exception as exc:messagebox.showerror("Case folder",str(exc))
    def open_rcs():
        path=filedialog.askopenfilename(title="Select independently acquired RCS interchange",
              filetypes=[("Neverklear RCS JSON","*.json")])
        if not path:return
        if not messagebox.askyesno("RCS source limitations",
              "This reads an external, already acquired RCS interchange JSON. "
              "We cannot independently verify its protocol identity, source authenticity "
              "or completeness. Continue?"):
            return
        def worker():
            metadata,rows,digest=import_rcs(path)
            emit("acquired",(Path(path),metadata,rows,digest))
        background(worker)
    def open_prior():
        path=filedialog.askopenfilename(title="Open an existing Neverklear evidence ZIP",
               filetypes=[("Neverklear ZIP","*.zip")])
        if not path:return
        def worker():
            meta,rows,digest=verify(path)
            emit("acquired",(Path(path),meta,rows,digest))
        background(worker)
    def save_pdf():
        if archive is None:return
        try:
            destination=folder()/("Neverklear-"+case.get()+"-"+
                    datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")+
                    "-"+uuid.uuid4().hex[:6]+".pdf")
        except Exception as ex:messagebox.showerror("PDF destination",str(ex));return
        status.set("Generating readable PDF, with original ZIP SHA-256 verification...")
        def worker():
            digest=export_pdf(destination,manifest,acquired,source_hash,archive)
            emit("pdf",(destination,digest))
        background(worker)
    def poll():
        nonlocal loaded_catalog,working,current_job,loaded_scope
        while True:
            try:kind,value=events.get_nowait()
            except queue.Empty:break
            if kind=="idle":
                working=False;load_button.configure(state="normal")
                start_button.configure(state="normal")
            elif kind=="devices":
                device.configure(values=value)
                if len(value)==1:serial.set(value[0])
                status.set(f"{len(value)} authorized device(s) detected. Select phone, date range and SMS/MMS, then Load conversations.")
            elif kind=="catalog":
                loaded_catalog=value[0]
                loaded_scope=value[2]
                selected.clear();display_rows()
                reconciliation=loaded_catalog.get("catalog_normalization",{})
                duplicates=reconciliation.get("duplicate_source_thread_rows",0)
                warning=(f" Reconciled {duplicates} repeated provider row(s); original catalog SHA-256 retained."
                         if duplicates else "")
                if reconciliation.get("inconsistent_preview_counts"):
                    warning+=" Provider preview counts disagreed; verify actual exported records."
                status.set(f"{len(loaded_catalog['conversations'])} unique conversations in selected scope."
                           +warning+" Contact labels unverified; RCS-only threads may be absent.")
            elif kind=="job":current_job=value
            elif kind=="progress":
                phase,sms_count,mms_count,parts=value
                status.set(f"{phase}  |  SMS {sms_count} · MMS {mms_count} · Parts {parts} (working on phone)")
            elif kind=="status":status.set(value)
            elif kind=="acquired":present(*value)
            elif kind=="web_ready":
                status.set("Paired browser opened. Pair with Google Messages if needed, open the chat, then click Capture opened chat.")
            elif kind=="web_status":status.set(str(value))
            elif kind=="web_captured":
                path,metadata,rows,digest,coverage=value
                present(path,metadata,rows,digest)
                status.set(f"Captured {len(rows)} dated Google Messages web records; "
                           f"paging: {coverage.get('stop_reason')}; "
                           f"undated: {coverage.get('undated_count')}; source SHA-256: {digest}. "
                           "Transport and completeness UNVERIFIED.")
            elif kind=="web_error":
                status.set("Web capture failed: "+str(value))
                messagebox.showerror("Messages web",str(value))
            elif kind=="web_closed":
                status.set("Paired browser session closed; case-local profile persists.")
            elif kind=="pdf":
                path,digest=value
                status.set("Derived PDF saved locally: "+str(path)+"  |  SHA-256 "+digest)
                messagebox.showinfo("PDF exported","Saved PDF:\n"+str(path))
            elif kind=="error":
                status.set("Operation failed: "+str(value))
                messagebox.showerror("Mobile Forensics",str(value))
        window.after(130,poll)
    window.after(130,poll)
    window.after(250,detect)
    window.mainloop()

if __name__=="__main__":
    main()
