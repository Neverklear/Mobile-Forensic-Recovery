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
import restricted_rcs
from contact_selection import contact_index,matching_contacts,selected_contact_threads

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
    loaded_serial=None
    loaded_case=None
    sms=tk.BooleanVar(value=True)
    mms=tk.BooleanVar(value=True)
    media=tk.BooleanVar(value=False)
    authorization=tk.BooleanVar(value=False)
    search=tk.StringVar()
    directory=tk.StringVar(value=str(default_import_folder()))
    events=queue.Queue()
    loaded_catalog={}
    selected=set()
    acquire_mode=tk.StringVar(value="all")
    archive=None
    source_hash=None
    manifest={}
    acquired=[]
    current_job=None
    working=False
    prompted_restricted_serials=set()
    restricted_probe_cache={}
    rcs_status=tk.StringVar(value="RCS provider access: not checked")
    rowids={}
    ttk.Label(window,text="NEVERKLEAR  /  MOBILE ACQUISITION",
              font=("TkDefaultFont",17,"bold")).pack(anchor="w",padx=16,pady=(14,3))
    ttk.Label(window,text="USB companion • Android Telephony SMS/MMS + accessible RCS-like records • Source coverage varies",
              foreground="#555555").pack(anchor="w",padx=16,pady=(0,8))
    connection=ttk.LabelFrame(window,text="1  ·  Connected phone and case",padding=8)
    connection.pack(fill="x",padx=16,pady=4)
    upper=ttk.Frame(connection);upper.pack(fill="x")
    ttk.Label(upper,text="Phone").pack(side="left")
    device=ttk.Combobox(upper,textvariable=serial,state="readonly",width=28,values=[])
    device.pack(side="left",padx=8)
    ttk.Button(upper,text="Detect / refresh",command=lambda:detect()).pack(side="left",padx=3)
    ttk.Button(upper,text="Open phone permissions",command=lambda:open_phone()).pack(side="left",padx=3)
    ttk.Button(upper,text="RCS access",command=lambda:manage_rcs()).pack(side="left",padx=3)
    ttk.Label(upper,textvariable=rcs_status).pack(side="left",padx=6)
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
    browser=ttk.LabelFrame(window,text="3  ·  Choose acquisition scope",padding=8)
    browser.pack(fill="both",expand=True,padx=16,pady=5)
    modes=ttk.Frame(browser);modes.pack(fill="x",pady=(0,8))
    ttk.Label(modes,text="Acquire").pack(side="left",padx=(0,12))
    for caption,value in [
        ("All conversations in date range","all"),
        ("Only a specific contact","contact"),
        ("Manual conversation selection","manual"),
    ]:
        ttk.Radiobutton(modes,text=caption,variable=acquire_mode,
                        value=value,command=lambda:on_mode_change()).pack(side="left",padx=10)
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
        ("sms","SMS",60),("mms","MMS/RCS*",80),("latest","Latest message UTC",170),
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
            values=("ALL" if acquire_mode.get()=="all" else
                    "☑" if tid in selected else "☐",summary,
                    row.get("sms_count",0),row.get("mms_count",0),
                    str(row.get("last_utc",""))[:19],preview_text[:140])
            table.insert("","end",iid=tid,values=values)
            rowids[tid]=row
        available=len(loaded_catalog.get("conversations",[]))
        if acquire_mode.get()=="all":
            count.set(f"ALL {available} available conversation(s)")
        else:
            count.set(f"{len(selected)} selected • {available} available")
    search.trace_add("write",display_rows)
    def toggle(_=None):
        if acquire_mode.get()!="manual":return
        iid=table.focus()
        if not iid:return
        if iid in selected:selected.remove(iid)
        elif len(selected)<50:selected.add(iid)
        else:
            messagebox.showerror("Selection limit","The alpha acquisition supports up to 50 conversations.")
            return
        authorization.set(False)
        table.set(iid,"check","☑" if iid in selected else "☐")
        count.set(f"{len(selected)} selected • {len(loaded_catalog.get('conversations',[]))} available")
    table.bind("<Double-1>",toggle)
    table.bind("<Return>",toggle)
    def choose_by_contact():
        if acquire_mode.get()!="contact":return
        index=contact_index(loaded_catalog)
        if not index:
            messagebox.showinfo("No matched contacts",
                "No contact-number references were found in the current date-scoped catalog. "
                "Grant Contacts permission on the phone if names are missing, then reload.",
                parent=window)
            return
        dialog=tk.Toplevel(window)
        dialog.title("Select contacts · current date range")
        dialog.geometry("760x525")
        dialog.transient(window)
        dialog.grab_set()
        ttk.Label(dialog,text="Choose saved contacts or numbers from the loaded conversation catalog.",
                  font=("TkDefaultFont",11,"bold")).pack(anchor="w",padx=12,pady=(12,4))
        ttk.Label(dialog,text="Names are unverified device labels; each number stays separate. "
                  "Selecting a contact exports matching full conversation threads, "
                  "which may also include other participants.",
                  wraplength=730).pack(anchor="w",padx=12)
        term=tk.StringVar()
        search_row=ttk.Frame(dialog);search_row.pack(fill="x",padx=12,pady=8)
        ttk.Label(search_row,text="Find contact").pack(side="left")
        ttk.Entry(search_row,textvariable=term).pack(side="left",fill="x",expand=True,padx=8)
        inner=ttk.Frame(dialog);inner.pack(fill="both",expand=True,padx=12)
        choices=tk.Listbox(inner,selectmode="extended",exportselection=False)
        scrollbar=ttk.Scrollbar(inner,orient="vertical",command=choices.yview)
        choices.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right",fill="y")
        choices.pack(side="left",fill="both",expand=True)
        shown=[]
        checked=set()
        def remember(_=None):
            # Extended Listbox selection is local to the filtered view;
            # preserve explicitly selected entries across search changes.
            checked.difference_update(shown)
            checked.update(shown[i] for i in choices.curselection())
        def refresh(*_):
            nonlocal shown
            previous=set(shown)
            current={shown[i] for i in choices.curselection()}
            checked.difference_update(previous)
            checked.update(current)
            visible=matching_contacts(index,term.get())
            # Use object identity so duplicate display labels stay distinct.
            locations={id(row):i for i,row in enumerate(index)}
            shown=[locations[id(row)] for row in visible]
            choices.delete(0,"end")
            for position,row in zip(shown,visible):
                choices.insert("end",f'{row["name"]}  |  {row["address"]}  '
                              f'|  {len(row["threads"])} thread(s)')
                if position in checked:
                    choices.selection_set(choices.size()-1)
        term.trace_add("write",refresh)
        refresh()
        def apply():
            remember()
            try:
                ids,_=selected_contact_threads(index,sorted(checked))
                if not ids:
                    raise ValueError("No matching conversations")
            except ValueError as exc:
                messagebox.showerror("Contact selection",str(exc),parent=dialog)
                return
            # The phone's own number may appear as an MMS participant. A
            # multi-address catalog row alone does not prove a group chat.
            # Replace any prior selection; a contact-scoped export must not
            # silently include threads selected during another investigation.
            selected.clear()
            selected.update(ids)
            authorization.set(False)
            search.set("")  # Show all chosen threads for explicit review.
            display_rows()
            status.set(f"Selected ONLY {len(ids)} conversation(s) for the chosen contact number(s). "
                       "Review them and re-confirm acquisition authorization.")
            dialog.destroy()
        bottom_row=ttk.Frame(dialog);bottom_row.pack(fill="x",padx=12,pady=12)
        ttk.Button(bottom_row,text="Use only these contacts",command=apply).pack(side="right")
        ttk.Button(bottom_row,text="Cancel",command=dialog.destroy).pack(side="right",padx=8)
        ttk.Label(bottom_row,text="Ctrl/Shift-click to choose multiple entries.").pack(side="left")
    actions=ttk.Frame(browser);actions.pack(fill="x")
    instruction=tk.StringVar(value="All accessible conversations in the chosen date range will be acquired.")
    ttk.Label(actions,textvariable=instruction).pack(side="left")
    contact_button=ttk.Button(actions,text="Choose contact(s)…",command=choose_by_contact,
                              state="disabled")
    contact_button.pack(side="left",padx=12)
    def clear_selection():
        selected.clear()
        authorization.set(False)
        display_rows()
    def select_visible():
        # Explicitly replace the selection; never exceed 50 or add hidden rows.
        selected.clear()
        selected.update(table.get_children()[:50])
        authorization.set(False)
        display_rows()
    clear_button=ttk.Button(actions,text="Clear selection",command=clear_selection,state="disabled")
    clear_button.pack(side="right")
    visible_button=ttk.Button(actions,text="Select first 50 visible",
                              command=select_visible,state="disabled")
    visible_button.pack(side="right",padx=8)
    def on_mode_change():
        # Never carry an old contact/manual selection into a different scope.
        selected.clear()
        authorization.set(False)
        kind=acquire_mode.get()
        contact_button.configure(state="normal" if kind=="contact" else "disabled")
        clear_button.configure(state="normal" if kind=="manual" else "disabled")
        visible_button.configure(state="normal" if kind=="manual" else "disabled")
        if kind=="all":
            instruction.set("All accessible conversations in the chosen date range will be acquired.")
            start_button.configure(text="Acquire all conversations")
        elif kind=="contact":
            instruction.set("Choose one or more contacts; only their matching threads will be acquired.")
            start_button.configure(text="Acquire contact conversations")
        else:
            instruction.set("Double-click individual conversations to select them (up to 50).")
            start_button.configure(text="Acquire selected")
        display_rows()
    acquisition=ttk.LabelFrame(window,text="4  ·  Acquire, verify, and export",padding=8)
    acquisition.pack(fill="both",expand=True,padx=16,pady=5)
    buttons=ttk.Frame(acquisition);buttons.pack(fill="x")
    ttk.Checkbutton(buttons,text="I confirm authorization for this acquisition scope",
                    variable=authorization).pack(side="left")
    start_button=ttk.Button(buttons,text="Acquire all conversations",command=lambda:acquire())
    start_button.pack(side="right",padx=3)
    ttk.Button(buttons,text="Cancel acquisition",command=lambda:cancel()).pack(side="right",padx=3)
    pdf_button=ttk.Button(buttons,text="Export verified conversations to PDF",
                   command=lambda:save_pdf(),state="disabled")
    pdf_button.pack(side="right",padx=9)
    ttk.Button(buttons,text="Open prior verified ZIP",command=lambda:open_prior()).pack(side="right",padx=7)
    ttk.Button(buttons,text="Import authorized RCS JSON",command=lambda:open_rcs()).pack(side="right",padx=7)
    ttk.Button(buttons,text="Open case folder",command=lambda:open_folder()).pack(side="right",padx=7)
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
    def offer_restricted_access(serial_id,initial):
        """Runs on Tk thread; grants restricted access only after explicit approval."""
        if serial_id in prompted_restricted_serials:return False
        prompted_restricted_serials.add(serial_id)
        if not initial.get("supported") or initial.get("explicitly_allowed"):
            return False
        return messagebox.askyesno(
            "Android 17 — include restricted RCS records?",
            "Android may hide end-to-end encrypted RCS messages from ordinary SMS/MMS "
            "queries. Permit Neverklear to read restricted TelephonyProvider messages "
            "using your already-authorized USB debugging connection?\n\n"
            "This is a reversible Android permission change for the Neverklear app; "
            "Google Messages stays the default messaging app and no messages are modified. "
            "Select No to continue with currently accessible messages. "
            "You can later revoke access through RCS access.",
            parent=window,default="no")
    def manage_rcs():
        try:phone=serial_required()
        except Exception as exc:
            messagebox.showerror("Phone required",str(exc));return
        status.set("Checking restricted RCS access on the connected Android phone...")
        def work():emit("rcs_manage_probe",(phone,restricted_rcs.probe(phone)))
        background(work)
    def set_restricted_permission(phone,allow,before):
        status.set("Updating Android restricted-message read access..." if allow
                   else "Restoring Android default message-access policy...")
        def work():
            after=restricted_rcs.set_access(phone,allow)
            emit("rcs_access_changed",(phone,allow,before,after))
        background(work)
    def load_catalog():
        nonlocal loaded_catalog,loaded_scope,loaded_serial,loaded_case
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
        # Invalidate old catalog immediately; stale contacts must not be reused
        # while a different phone, scope, or case is being loaded.
        loaded_catalog={}
        selected.clear()
        authorization.set(False)
        display_rows()
        loaded_scope=None
        loaded_serial=None
        loaded_case=None
        status.set("Reading selected-date SMS/MMS catalog and saved contact references directly from the phone...")
        def work():
            usb_bridge.call(value,"ping")
            state=restricted_rcs.probe(value)
            emit("rcs_probe",(value,state))
            if (state["supported"] and not state["explicitly_allowed"] and
                    value not in prompted_restricted_serials):
                decision={"approve":False}
                responded=threading.Event()
                emit("rcs_initial_choice",(value,state,decision,responded))
                if not responded.wait(120):
                    emit("status","RCS permission decision timed out; continuing with existing provider access.")
                elif decision["approve"]:
                    before=state
                    state=restricted_rcs.set_access(value,True)
                    emit("rcs_access_changed",(value,True,before,state))
            result,digest,raw=usb_bridge.catalog(value,opts)
            dest=destination_folder/("neverklear-usb-catalog-"+uuid.uuid4().hex+".json")
            with open(dest,"xb") as output:
                output.write(raw);output.flush();os.fsync(output.fileno())
            emit("catalog",(result,digest,(chosen_range,sms_enabled,mms_enabled),state,value,opts["case"]))
        background(work)
    def acquire():
        try:
            if not authorization.get():
                raise ValueError("Confirm authorization for the selected conversations")
            if not loaded_catalog:
                raise ValueError("Load conversations first")
            value=serial_required()
            if value!=loaded_serial or case.get()!=loaded_case:
                raise ValueError("Phone or case changed; reload conversations before acquiring")
            chosen_range=range_scope()
            if loaded_scope!=(chosen_range,sms.get(),mms.get()):
                raise ValueError("The date or message source selection changed; reload conversations first")
            known={r["thread_id"] for r in loaded_catalog["conversations"]}
            choice=acquire_mode.get()
            if choice=="all":
                if not known:
                    raise ValueError("No accessible conversations in this date range")
                config=usb_bridge.options(sms=sms.get(),mms=mms.get(),
                        media=media.get(),case=case.get(),all_threads=True,
                        **chosen_range)
            elif choice in ("contact","manual"):
                ids=sorted(selected,key=int)
                if not ids:
                    raise ValueError("Choose a contact or manually select a conversation first")
                if not set(ids).issubset(known):
                    raise ValueError("Selection changed; refresh conversations")
                config=usb_bridge.options(sms=sms.get(),mms=mms.get(),
                        media=media.get(),threads=ids,case=case.get(),**chosen_range)
            else:
                raise ValueError("Choose All conversations, Contact, or Manual acquisition")
            destination_folder=folder()
        except Exception as exc:
            messagebox.showerror("Cannot acquire",str(exc));return
        if choice=="all" and not messagebox.askyesno(
                "Confirm full acquisition",
                f"Acquire ALL {len(known)} accessible conversations in the loaded date "
                "and SMS/MMS scope? This can include sensitive messages and substantial "
                "attachments. The phone will re-read the provider at acquisition time.",
                default="no",parent=window):
            return
        status.set("Requesting "+("all available" if choice=="all" else "selected")+
                   " message-provider records from the authorized phone...")
        def work():
            permission_state=restricted_rcs.probe(value)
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
                                       destination_folder,verify,
                                       permission_context=permission_state)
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
            status.set(f"Verified {len(rows)} accessible Android message-provider records. "
                       f"Evidence ZIP: {path}. SHA-256: {digest}. "
                       "MMS/RCS classification and source completeness must be verified independently.")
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
        nonlocal loaded_catalog,working,current_job,loaded_scope,loaded_serial,loaded_case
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
            elif kind=="rcs_probe":
                phone,state=value
                restricted_probe_cache[phone]=state
                rcs_status.set("RCS provider access: "+
                    ("enabled" if state["explicitly_allowed"] else
                     "OS default" if state["supported"] else "unsupported"))
            elif kind=="rcs_initial_choice":
                phone,state,decision,responded=value
                try:decision["approve"]=offer_restricted_access(phone,state)
                finally:responded.set()
            elif kind=="rcs_manage_probe":
                phone,state=value
                restricted_probe_cache[phone]=state
                enabled=state.get("explicitly_allowed",False)
                if not state.get("supported"):
                    rcs_status.set("RCS provider access: unavailable")
                    messagebox.showinfo("Unsupported Android build",
                       "This device does not expose the Android 17 restricted-message AppOp.")
                elif enabled:
                    if messagebox.askyesno("Revoke RCS read access?",
                       "Restore Android's default restricted-message access policy "
                       "for Neverklear? This does not delete acquired evidence or "
                       "change the default SMS app.",default="no",parent=window):
                        set_restricted_permission(phone,False,state)
                elif messagebox.askyesno("Allow restricted RCS read access?",
                    "Permit Neverklear to read restricted message-provider records "
                    "on this authorized device? This does not change Google Messages "
                    "or send messages. The change is reversible.",default="no",parent=window):
                    prompted_restricted_serials.add(phone)
                    set_restricted_permission(phone,True,state)
            elif kind=="rcs_access_changed":
                phone,allowed,before,after=value
                restricted_probe_cache[phone]=after
                # Permission changes may alter which provider rows are visible.
                # Never allow an acquisition from a pre-change catalog.
                loaded_catalog={}
                loaded_scope=None
                loaded_serial=None
                loaded_case=None
                selected.clear()
                authorization.set(False)
                display_rows()
                rcs_status.set("RCS provider access: "+
                    ("enabled" if after["explicitly_allowed"] else "OS default"))
                status.set("Android restricted-message AppOp "+
                    ("enabled" if allowed else "restored to OS default")+
                    ". Prior catalog and selections cleared; reload conversations.")
            elif kind=="catalog":
                loaded_catalog=value[0]
                loaded_scope=value[2]
                loaded_serial=value[4]
                loaded_case=value[5]
                restricted_probe_cache[value[4]]=value[3]
                selected.clear();display_rows()
                reconciliation=loaded_catalog.get("catalog_normalization",{})
                duplicates=reconciliation.get("duplicate_source_thread_rows",0)
                warning=(f" Reconciled {duplicates} repeated provider row(s); original catalog SHA-256 retained."
                         if duplicates else "")
                if reconciliation.get("inconsistent_preview_counts"):
                    warning+=" Provider preview counts disagreed; verify actual exported records."
                rcs_access="enabled" if value[3].get("explicitly_allowed") else "not enabled"
                rcs_status.set("RCS provider access: "+rcs_access)
                status.set(f"{len(loaded_catalog['conversations'])} unique conversations in selected scope."
                           +warning+f" Restricted-message access {rcs_access}. "
                           "SMS/MMS and accessible RCS-like rows may appear; individual transport and completeness unverified.")
            elif kind=="job":current_job=value
            elif kind=="progress":
                phase,sms_count,mms_count,parts=value
                status.set(f"{phase}  |  SMS {sms_count} · MMS {mms_count} · Parts {parts} (working on phone)")
            elif kind=="status":status.set(value)
            elif kind=="acquired":present(*value)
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
