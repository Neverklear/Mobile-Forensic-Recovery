"""Single-window USB forensic alpha: connect, scope, choose, acquire, PDF."""
import json
import os
from pathlib import Path
import queue
import subprocess
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog,messagebox,ttk
import uuid
from datetime import datetime,timezone,date,timedelta

import usb_bridge
from adb_bridge import default_import_folder
from conversation_ui import (labels_from_manifest,summarize_threads,preview,moment)
from viewer import verify
from pdf_report import export_pdf
from case_package import export_case_package
from media_export import export_media_files
from rcs_import import import_rcs
import restricted_rcs
from acquisition_modes import acquisition_plan
from ui_themes import ThemeController, THEMES, preference_theme

DAYS={"Last 7 days":7,"Last 30 days":30,"Last 90 days":90,
      "Last 365 days":365,"All available dates":0}

def main():
    window=tk.Tk()
    window.title("NEVERKLEAR | Mobile Forensic Recovery — USB acquisition")
    window.geometry("1250x780")
    window.minsize(940,650)
    status=tk.StringVar(value="Connect an authorized Android phone. Initial SMS/Contacts permission and USB trust are approved once on the phone.")
    serial=tk.StringVar()
    case=tk.StringVar(value="LAB-USB")
    days=tk.StringVar(value="Last 7 days")
    from_date=tk.StringVar()
    through_date=tk.StringVar()
    loaded_scope=None
    loaded_serial=None
    loaded_case=None
    loaded_contact_id=None
    loaded_contact_name=None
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
    case_package_path=None
    source_hash=None
    manifest={}
    acquired=[]
    current_job=None
    working=False
    progress_active=False
    progress_started_at=None
    progress_totals={"sms":0,"mms":0}
    prompted_restricted_serials=set()
    restricted_probe_cache={}
    rcs_status=tk.StringVar(value="RCS provider access: not checked")
    rowids={}
    selection_summary=tk.StringVar(value="No conversations loaded")
    acquire_button_text=tk.StringVar(value="Acquire")
    custom_dates_visible=tk.BooleanVar(value=False)
    theme_controller=ThemeController(window)
    active_theme=tk.StringVar(value=preference_theme())

    # The icon and logo are optional so an unpacked checkout still boots.
    logo=None
    try:
        from PIL import Image, ImageTk
        icon_path=Path(__file__).resolve().parent/"assets"/"neverklear.png"
        if icon_path.is_file():
            icon_image=Image.open(icon_path).convert("RGBA")
            window_icon=ImageTk.PhotoImage(icon_image.resize((64,64),Image.Resampling.LANCZOS))
            window.iconphoto(True,window_icon)
            logo=ImageTk.PhotoImage(icon_image.resize((38,38),Image.Resampling.LANCZOS))
            window._neverklear_icons=(window_icon,logo)
    except (OSError,ImportError,tk.TclError):
        pass

    # A compact title bar keeps the acquisition workbench visible at 1366x768.
    header=ttk.Frame(window,style="Header.TFrame",padding=(15,7))
    header.pack(fill="x")
    if logo is not None:
        ttk.Label(header,image=logo,style="Subtitle.TLabel").pack(side="left",padx=(0,9))
    header_text=ttk.Frame(header,style="Header.TFrame")
    header_text.pack(side="left",fill="x",expand=True)
    ttk.Label(header_text,text="Mobile Forensic Recovery",
              style="Title.TLabel").pack(anchor="w")
    ttk.Label(header_text,text="NEVERKLEAR   /   Digital Evidence Lab",
              style="Brand.TLabel").pack(anchor="w")
    ttk.Button(header,text="Help  ↗",command=lambda:webbrowser.open(
               "https://www.neverklear.tech")).pack(side="right",padx=8)

    navigation=ttk.Notebook(window)
    navigation.pack(fill="both",expand=True,padx=12,pady=(4,2))
    acquire_tab=ttk.Frame(navigation,padding=(6,5))
    review_tab=ttk.Frame(navigation,padding=(8,7))
    navigation.add(acquire_tab,text="  Acquire  ")
    navigation.add(review_tab,text="  Results & Export  ")

    connection=ttk.LabelFrame(acquire_tab,text="1   PHONE",padding=(9,7))
    connection.pack(fill="x",padx=6,pady=(2,5))
    upper=ttk.Frame(connection);upper.pack(fill="x")
    ttk.Label(upper,text="Phone").pack(side="left")
    device=ttk.Combobox(upper,textvariable=serial,state="readonly",width=28,values=[])
    device.pack(side="left",padx=8)
    ttk.Button(upper,text="Refresh",command=lambda:detect()).pack(side="left",padx=3)
    ttk.Label(upper,text="Case ID").pack(side="left",padx=(18,4))
    ttk.Entry(upper,textvariable=case,width=20).pack(side="left",padx=3)
    ttk.Label(upper,textvariable=rcs_status,style="Muted.TLabel").pack(side="right",padx=8)
    scope=ttk.LabelFrame(acquire_tab,text="2   MESSAGE SCOPE",padding=(9,7))
    scope.pack(fill="x",padx=6,pady=(0,5))
    line=ttk.Frame(scope);line.pack(fill="x")
    ttk.Label(line,text="Dates").pack(side="left")
    ttk.Combobox(line,textvariable=days,state="readonly",
                 values=list(DAYS),width=19).pack(side="left",padx=7)
    ttk.Checkbutton(line,text="SMS",variable=sms).pack(side="left",padx=10)
    ttk.Checkbutton(line,text="MMS / RCS-like",variable=mms).pack(side="left",padx=8)
    ttk.Checkbutton(line,text="Include pictures & videos",
                    variable=media).pack(side="left",padx=12)
    custom_dates_button=ttk.Button(line,text="Custom dates…",
                                    command=lambda:toggle_custom_dates())
    custom_dates_button.pack(side="right",padx=4)
    exact=ttk.Frame(scope)
    ttk.Label(exact,text="From  (YYYY-MM-DD)").pack(side="left",padx=(2,5))
    ttk.Entry(exact,textvariable=from_date,width=13).pack(side="left",padx=(0,15))
    ttk.Label(exact,text="Through  (YYYY-MM-DD)").pack(side="left",padx=(0,5))
    ttk.Entry(exact,textvariable=through_date,width=13).pack(side="left")
    ttk.Label(exact,text="Inclusive dates • workstation local time",
              style="Muted.TLabel").pack(side="left",padx=12)

    # Build the fixed acquisition footer BEFORE the expandable conversation
    # list so it remains reachable on laptops and at increased display scaling.
    acquisition_controls=ttk.Frame(acquire_tab,padding=(9,7))
    acquisition_controls.pack(side="bottom",fill="x",padx=6,pady=(3,6))

    browser=ttk.LabelFrame(acquire_tab,text="3   CONVERSATIONS",padding=(9,7))
    browser.pack(fill="both",expand=True,padx=6,pady=(0,4))
    browser_header=ttk.Frame(browser)
    browser_header.pack(fill="x",pady=(0,5))
    source_label=tk.StringVar(value="Choose All conversations or One contact to load.")
    ttk.Label(browser_header,textvariable=source_label).pack(side="left",fill="x",expand=True)
    # Two genuinely different phone-side paths, not an all-list client filter.
    load_contact_button=ttk.Button(browser_header,text="Choose one contact…",
                                   command=lambda:load_phone_contacts())
    load_contact_button.pack(side="right",padx=(7,0))
    load_button=ttk.Button(browser_header,text="All conversations",
                           command=lambda:load_catalog())
    load_button.pack(side="right",padx=(7,0))
    progress_phase=tk.StringVar(value="Ready")
    progress_detail=tk.StringVar(value="")
    elapsed_label=tk.StringVar(value="")
    activity=ttk.Frame(acquisition_controls)
    ttk.Label(activity,textvariable=progress_phase,
              style="Brand.TLabel").pack(anchor="w")
    progressbar=ttk.Progressbar(activity,mode="indeterminate",maximum=100)
    progressbar.pack(fill="x",pady=3)
    activity_detail=ttk.Frame(activity)
    activity_detail.pack(fill="x")
    ttk.Label(activity_detail,textvariable=progress_detail,
              style="Muted.TLabel").pack(side="left")
    ttk.Label(activity_detail,textvariable=elapsed_label,
              style="Muted.TLabel").pack(side="right")
    searchline=ttk.Frame(browser);searchline.pack(fill="x")
    ttk.Label(searchline,text="Find").pack(side="left")
    ttk.Entry(searchline,textvariable=search).pack(
        side="left",fill="x",expand=True,padx=(7,9))
    count=tk.StringVar(value="No conversations")
    ttk.Label(searchline,textvariable=count,
              style="Muted.TLabel").pack(side="right",padx=4)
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
    def update_selection_stats():
        # Search affects only what's visible, never the acquisition scope.
        rows=loaded_catalog.get("conversations",[])
        available=len(rows)
        mode=acquire_mode.get()
        relevant=rows if mode=="all" else [
            row for row in rows if row["thread_id"] in selected]
        chosen=len(relevant)
        if not available:
            count.set("No conversations loaded")
            selection_summary.set("No conversations loaded")
            acquire_button_text.set("Acquire")
        else:
            count.set(f"{chosen} checked / {available} found" if mode!="all"
                      else f"{available} conversations found")
            sms_total=sum(int(row.get("sms_count",0)) for row in relevant)
            mms_total=sum(int(row.get("mms_count",0)) for row in relevant)
            selection_summary.set(
                f"{chosen:,} conversations  ·  ~{sms_total:,} SMS  ·  "
                f"~{mms_total:,} MMS/RCS-like records")
            acquire_button_text.set(
                f"Acquire all {chosen}" if mode=="all"
                else f"Acquire {chosen} selected")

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
        update_selection_stats()
    search.trace_add("write",display_rows)
    def jump_to_checked():
        if not selected:
            messagebox.showinfo("No checked conversations",
                                "Check at least one conversation in the table.",parent=window)
            return
        # A search or scrollbar position can hide the sole checked thread.
        # Reset search only for viewing; never modify selection or scope.
        search.set("")
        tid=next((row["thread_id"] for row in loaded_catalog.get("conversations",[])
                  if row["thread_id"] in selected),None)
        if tid and table.exists(tid):
            table.see(tid)
            table.focus(tid)
            table.selection_set(tid)

    def toggle_thread(tid):
        # The contact-only path may omit individual group or historical threads.
        # Never allow selection outside its phone-scoped catalog.
        if working or acquire_mode.get() not in ("manual","contact"):
            return
        known={row["thread_id"] for row in loaded_catalog.get("conversations",[])}
        if tid not in known:return
        if tid in selected:
            selected.remove(tid)
        elif len(selected)<50:
            selected.add(tid)
        else:
            messagebox.showerror("Selection limit",
                                 "Select no more than 50 conversation threads.")
            return
        authorization.set(False)
        if table.exists(tid):
            table.set(tid,"check","☑" if tid in selected else "☐")
        update_selection_stats()
        status.set("Conversation selection updated. Review the count and confirm authorization again.")

    def toggle(_=None):
        tid=table.focus()
        if tid:toggle_thread(tid)

    def click_checkbox(event):
        if table.identify_region(event.x,event.y)!="cell":
            return
        if table.identify_column(event.x)!="#1":
            return
        tid=table.identify_row(event.y)
        if tid:
            table.focus(tid)
            toggle_thread(tid)

    def double_click_row(event):
        # A click on the Select column is already handled by click_checkbox.
        if table.identify_region(event.x,event.y)=="cell" and (
                table.identify_column(event.x)!="#1"):
            tid=table.identify_row(event.y)
            if tid:toggle_thread(tid)

    table.bind("<ButtonRelease-1>",click_checkbox)
    table.bind("<Double-1>",double_click_row)
    table.bind("<Return>",toggle)
    table.bind("<space>",toggle)
    def show_phone_contacts(rows,source_serial):
        """Select a phone-book contact BEFORE querying any message catalog."""
        if source_serial!=serial.get():
            messagebox.showerror("Phone changed","Reconnect and refresh the phone contacts.")
            return
        dialog=tk.Toplevel(window)
        dialog.title("Choose one phone contact (no messages loaded yet)")
        dialog.geometry("780x520")
        dialog.transient(window)
        dialog.grab_set()
        ttk.Label(dialog,text="Select one phone contact to load only its conversations.",
                  font=("TkDefaultFont",11,"bold")).pack(anchor="w",padx=12,pady=(12,4))
        ttk.Label(dialog,text="This list comes from the phone's Contacts provider only. "
                  "No conversation catalog has been loaded.",
                  wraplength=740).pack(anchor="w",padx=12)
        term=tk.StringVar()
        searchbar=ttk.Frame(dialog);searchbar.pack(fill="x",padx=12,pady=8)
        ttk.Label(searchbar,text="Find contact").pack(side="left")
        entry=ttk.Entry(searchbar,textvariable=term)
        entry.pack(side="left",fill="x",expand=True,padx=8)
        inside=ttk.Frame(dialog);inside.pack(fill="both",expand=True,padx=12)
        listing=tk.Listbox(inside,selectmode="browse",exportselection=False)
        scrollbar=ttk.Scrollbar(inside,orient="vertical",command=listing.yview)
        listing.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right",fill="y")
        listing.pack(side="left",fill="both",expand=True)
        shown=[]
        def refresh(*_):
            shown.clear()
            listing.delete(0,"end")
            query=term.get().casefold().strip()
            for row in rows:
                text=row["name"]+" | "+", ".join(row["numbers"])
                if query and query not in text.casefold():continue
                shown.append(row)
                listing.insert("end",text[:240])
        term.trace_add("write",refresh)
        refresh()
        def use_contact(_=None):
            selection=listing.curselection()
            if not selection:return
            if source_serial!=serial.get():
                messagebox.showerror("Phone changed","Refresh phone contacts.",parent=dialog)
                return
            item=shown[selection[0]]
            dialog.destroy()
            load_catalog(contact_id=item["contact_id"],contact_name=item["name"])
        listing.bind("<Double-1>",use_contact)
        entry.focus_set()
        footer=ttk.Frame(dialog);footer.pack(fill="x",padx=12,pady=12)
        ttk.Button(footer,text="Load this contact's conversations",
                   command=use_contact).pack(side="right")
        ttk.Button(footer,text="Cancel",command=dialog.destroy).pack(side="right",padx=8)

    # Keep selection controls ABOVE the expanding table: the previous layout
    # pushed these and the acquisition buttons outside the visible viewport.
    actions=ttk.Frame(browser)
    instruction=tk.StringVar(value="Check the conversations to include.")
    ttk.Label(actions,textvariable=instruction).pack(side="left")
    def clear_selection():
        if working or acquire_mode.get() not in ("manual","contact"):return
        selected.clear()
        authorization.set(False)
        display_rows()
    def select_visible():
        if working:return
        if acquire_mode.get()=="contact":
            # Restore all of the phone-selected contact's matching threads,
            # even if the search box currently hides some rows.
            ids=[r["thread_id"] for r in loaded_catalog.get("conversations",[])]
        elif acquire_mode.get()=="manual":
            ids=list(table.get_children()[:50])
        else:return
        selected.clear()
        selected.update(ids[:50])
        authorization.set(False)
        display_rows()
    def switch_to_manual():
        if acquire_mode.get()!="all" or not loaded_catalog:
            messagebox.showerror("Load all first","Manual thread selection follows Load ALL.")
            return
        acquire_mode.set("manual")
        selected.clear()
        authorization.set(False)
        instruction.set("Double-click individual loaded threads to select up to 50.")
        clear_button.configure(state="normal")
        visible_button.configure(state="normal",text="Check first 50 shown")
        instruction.set("Check only the conversations you need.")
        if not actions.winfo_manager():
            actions.pack(fill="x",pady=(3,4),before=tablewrap)
        if not clear_button.winfo_manager():
            clear_button.pack(side="right",padx=(5,0))
            visible_button.pack(side="right",padx=5)
        display_rows()
    clear_button=ttk.Button(actions,text="Clear checked",command=clear_selection)
    visible_button=ttk.Button(actions,text="Check all matching",command=select_visible)
    def restore_full_scope():
        if loaded_catalog and not loaded_contact_id:
            set_acquisition_mode("all")
        else:
            messagebox.showinfo(
                "Load all conversations",
                "Use All conversations to retrieve the full catalog before "
                "selecting or restoring full scope.",parent=window)

    def set_acquisition_mode(mode,contact_name=None):
        acquire_mode.set(mode)
        selected.clear()
        authorization.set(False)
        if mode=="all":
            actions.pack_forget()
            visible_button.pack_forget()
            clear_button.pack_forget()
            source_label.set("All available conversations on this phone")
        else:
            source_label.set(
                "Conversations with "+str(contact_name) if mode=="contact"
                else "Choose individual conversations")
            instruction.set("Uncheck any conversation you don't want to acquire.")
            visible_button.configure(text="Check all matching" if mode=="contact"
                                      else "Check first 50 shown")
            clear_button.configure(state="normal")
            visible_button.configure(state="normal")
            if not actions.winfo_manager():
                actions.pack(fill="x",pady=(3,4),before=tablewrap)
            if not clear_button.winfo_manager():
                clear_button.pack(side="right",padx=(5,0))
                visible_button.pack(side="right",padx=5)
        display_rows()
    # Sticky, minimal action bar. Packing it at the bottom ahead of the
    # expandable list keeps the actual Acquire action visible at any height.
    ttk.Separator(acquisition_controls).pack(fill="x",pady=(0,6))
    footer_heading=ttk.Label(acquisition_controls,textvariable=selection_summary,
                             style="Brand.TLabel")
    footer_heading.pack(anchor="w",pady=(0,5))
    destination_row=ttk.Frame(acquisition_controls)
    destination_row.pack(fill="x",pady=(0,5))
    ttk.Label(destination_row,text="Save evidence to").pack(side="left")
    ttk.Entry(destination_row,textvariable=directory,state="readonly").pack(
        side="left",fill="x",expand=True,padx=8)
    ttk.Button(destination_row,text="Browse…",command=lambda:choose_case_folder()).pack(
        side="right")
    buttons=ttk.Frame(acquisition_controls);buttons.pack(fill="x")
    ttk.Checkbutton(buttons,text="I confirm authorization for this acquisition",
                    variable=authorization).pack(side="left")
    start_button=ttk.Button(buttons,textvariable=acquire_button_text,
                            style="Accent.TButton",command=lambda:acquire())
    start_button.pack(side="right",padx=3)
    cancel_button=ttk.Button(buttons,text="Cancel acquisition",
                             command=lambda:cancel(),state="disabled")
    acquisition=ttk.LabelFrame(review_tab,text="VERIFIED RESULTS",padding=12)
    acquisition.pack(fill="both",expand=True,padx=6,pady=5)
    ttk.Label(acquisition,text="Browse verified conversations or open a saved evidence ZIP.",
              style="Muted.TLabel").pack(anchor="w",pady=(0,8))
    file_actions=ttk.Frame(acquisition)
    file_actions.pack(fill="x",pady=(0,10))
    ttk.Button(file_actions,text="Open evidence ZIP…",
               command=lambda:open_prior()).pack(side="left",padx=(0,10))
    package_button=ttk.Button(file_actions,text="Save readable case reports",
                              command=lambda:create_package(),state="disabled")
    package_button.pack(side="left",padx=(0,10))
    media_button=ttk.Button(file_actions,text="Save photos / videos…",
                             command=lambda:choose_media_export(),state="disabled")
    media_button.pack(side="left",padx=(0,10))
    open_package_button=ttk.Button(file_actions,text="Open case folder",
                              command=lambda:open_package(),state="disabled")
    open_package_button.pack(side="left")
    # Secondary imports and standalone PDF are accessible under File/Tools,
    # not competing with the four primary case-review actions.
    pdf_button=ttk.Button(file_actions,text="Full PDF report",
                          command=lambda:save_pdf(),state="disabled")
    # Share phase/elapsed text across tabs; progress is visible wherever the
    # operator navigates during a long acquisition or derived media export.
    review_activity=ttk.Frame(acquisition)
    ttk.Label(review_activity,textvariable=progress_phase,
              style="Brand.TLabel").pack(anchor="w")
    review_progressbar=ttk.Progressbar(review_activity,mode="indeterminate",maximum=100)
    review_progressbar.pack(fill="x",pady=3)
    review_progress_line=ttk.Frame(review_activity)
    review_progress_line.pack(fill="x")
    ttk.Label(review_progress_line,textvariable=progress_detail,
              style="Muted.TLabel").pack(side="left")
    ttk.Label(review_progress_line,textvariable=elapsed_label,
              style="Muted.TLabel").pack(side="right")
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
    def show_getting_started():
        """On-demand help instead of a permanently visible third tab."""
        popup=tk.Toplevel(window)
        popup.title("Getting started  ·  Mobile Forensic Recovery")
        popup.geometry("690x470")
        popup.transient(window)
        popup.grab_set()
        frame=ttk.Frame(popup,padding=18)
        frame.pack(fill="both",expand=True)
        ttk.Label(frame,text="Quick start",style="Title.TLabel").pack(anchor="w",pady=(0,10))
        content=tk.Text(frame,wrap="word",height=14,relief="flat",
                        font=("Segoe UI",11),padx=9,pady=8)
        content.pack(fill="both",expand=True)
        content.insert("1.0",
            "1  CONNECT AND CHOOSE A DATE RANGE\n"
            "Connect an authorized Android phone, select the device and case ID. "
            "Choose a date preset, or expand Custom dates. Include pictures and "
            "videos if you need the underlying MMS media.\n\n"
            "2  FIND THE CONVERSATIONS\n"
            "Click All conversations to load everything in the date range, or "
            "Choose one contact to load only that person's matching threads. "
            "Check or uncheck rows to refine a contact selection. For individual "
            "selection after loading All, use Tools > Select individual threads.\n\n"
            "3  ACQUIRE\n"
            "Review the selected conversation count at the bottom, choose the "
            "evidence destination, confirm authorization and click Acquire. "
            "The progress panel appears during collection and verification. "
            "Keep the phone connected until the evidence ZIP is verified.\n\n"
            "4  REVIEW AND EXPORT\n"
            "Open the Results & Export tab to browse verified conversations, "
            "create human-readable reports, or save each MMS photo/video as a "
            "separate file. Original evidence and hashes are retained.\n\n"
            "DEVICE TOOLS\n"
            "Android permissions and restricted RCS controls are under Tools. "
            "Themes are under View > Themes.\n\n"
            "LIMITATIONS\n"
            "Logical collection may omit private RCS, deleted data and "
            "unavailable media. Contact names are not authenticated identities; "
            "record actual chain of custody for evidentiary handling.")
        content.configure(state="disabled")
        ttk.Button(frame,text="Close",command=popup.destroy).pack(anchor="e",pady=(10,0))

    status_bar=ttk.Frame(window,style="Header.TFrame",padding=(18,9))
    status_bar.pack(fill="x")
    ttk.Label(status_bar,text="●",style="Brand.TLabel").pack(side="left",padx=(0,8))
    ttk.Label(status_bar,textvariable=status,style="Status.TLabel",
              wraplength=1100).pack(side="left",fill="x",expand=True)

    def toggle_custom_dates():
        expanded=not custom_dates_visible.get()
        custom_dates_visible.set(expanded)
        if expanded:
            exact.pack(fill="x",pady=(6,0),after=line)
        else:
            exact.pack_forget()
        update_custom_date_caption()

    def update_custom_date_caption(*_):
        active=bool(from_date.get().strip() or through_date.get().strip())
        custom_dates_button.configure(
            text=("Hide custom dates" if custom_dates_visible.get()
                  else "Custom dates (active)…" if active else "Custom dates…"))

    from_date.trace_add("write",update_custom_date_caption)
    through_date.trace_add("write",update_custom_date_caption)

    def serial_required():
        value=serial.get()
        if not value:raise ValueError("Connect and detect an authorized Android device")
        return value
    def choose_case_folder():
        if working:return
        initial=Path(directory.get()).expanduser()
        if not initial.is_dir():initial=Path.home()
        chosen=filedialog.askdirectory(parent=window,
              title="Choose where the case ZIP and readable reports will be saved",
              initialdir=str(initial),mustexist=True)
        if chosen:
            directory.set(chosen)
            status.set("Case ZIP and readable reports will be saved under: "+chosen)

    def folder():
        path=Path(directory.get()).expanduser()
        if path==default_import_folder() and not path.is_dir():
            path.mkdir(parents=True,exist_ok=True)
        if not path.is_dir():raise ValueError("Protected case storage folder unavailable")
        return path
    def emit(kind,value):
        events.put((kind,value))

    def start_progress(phase):
        nonlocal progress_active,progress_started_at
        if not activity.winfo_manager():
            activity.pack(fill="x",pady=(0,7),before=footer_heading)
        if not review_activity.winfo_manager():
            review_activity.pack(fill="x",pady=(0,7),before=bottom)
        progress_active=True
        progress_started_at=time.monotonic()
        progress_phase.set(phase)
        progress_detail.set("Waiting for the phone to respond; no completion estimate is available.")
        elapsed_label.set("Elapsed 00:00")
        progressbar.configure(mode="indeterminate",value=0)
        review_progressbar.configure(mode="indeterminate",value=0)
        progressbar.start(65)
        review_progressbar.start(65)

    def progress_stage(phase,detail=None):
        progress_phase.set(phase)
        if detail is not None:
            progress_detail.set(detail)

    def finish_progress(phase,success=False):
        nonlocal progress_active
        progress_active=False
        progressbar.stop()
        review_progressbar.stop()
        activity.pack_forget()
        review_activity.pack_forget()
        progress_phase.set(phase)
        cancel_button.configure(state="disabled")
        cancel_button.pack_forget()

    def update_elapsed():
        if progress_active and progress_started_at is not None:
            elapsed=int(time.monotonic()-progress_started_at)
            elapsed_label.set(f"Elapsed {elapsed//60:02d}:{elapsed%60:02d}")
        window.after(1000,update_elapsed)

    def background(task):
        nonlocal working
        if working:return
        working=True
        load_button.configure(state="disabled")
        load_contact_button.configure(state="disabled")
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
    def load_phone_contacts():
        """Independent entry point: phone address book only, no SMS/MMS catalog."""
        nonlocal loaded_catalog,loaded_scope,loaded_serial,loaded_case
        nonlocal loaded_contact_id,loaded_contact_name
        try:
            value=serial_required()
            range_scope()  # Validate dates before offering contact selection.
        except Exception as exc:
            messagebox.showerror("Contact search",str(exc));return
        loaded_catalog={}
        loaded_scope=None
        loaded_serial=None
        loaded_case=None
        loaded_contact_id=None
        loaded_contact_name=None
        selected.clear()
        authorization.set(False)
        search.set("")
        display_rows()
        actions.pack_forget()
        clear_button.pack_forget()
        visible_button.pack_forget()
        source_label.set("Looking up phone contacts (no message catalog loaded yet)")
        status.set("Loading the phone's contacts only. No message conversations requested.")
        def work():
            usb_bridge.call(value,"ping")
            data,sha=usb_bridge.contacts(value)
            emit("phone_contacts",(data["contacts"],value))
        background(work)

    def load_catalog(contact_id=None,contact_name=None):
        nonlocal loaded_catalog,loaded_scope,loaded_serial,loaded_case
        nonlocal loaded_contact_id,loaded_contact_name
        try:
            value=serial_required()
            chosen_range=range_scope()
            sms_enabled=sms.get()
            mms_enabled=mms.get()
            opts=usb_bridge.options(sms=sms_enabled,mms=mms_enabled,
                        media=media.get(),case=case.get(),
                        contact_id=contact_id,**chosen_range)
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
        loaded_contact_id=None
        loaded_contact_name=None
        source_label.set("Loading matching contact conversations..." if contact_id
                         else "Loading full conversation catalog...")
        status.set("Reading only selected contact's conversation metadata on the phone..."
                   if contact_id else
                   "Loading all accessible conversation metadata from the phone...")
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
            if contact_id is not None and (
                    result.get("contact_scoped") is not True or
                    result.get("contact_id") != contact_id):
                raise ValueError("Phone did not return the explicitly requested contact-scoped catalog")
            if contact_id is None and result.get("contact_scoped"):
                raise ValueError("Unexpected contact-scoped catalog in Load ALL mode")
            dest=destination_folder/("neverklear-usb-catalog-"+uuid.uuid4().hex+".json")
            with open(dest,"xb") as output:
                output.write(raw);output.flush();os.fsync(output.fileno())
            emit("catalog",(result,digest,(chosen_range,sms_enabled,mms_enabled),
                            state,value,opts["case"],contact_id,contact_name))
        background(work)
    def acquire():
        if working:return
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
            choice=acquire_mode.get()
            plan=acquisition_plan(choice,loaded_catalog,selected)
            if choice=="contact":
                if not loaded_contact_id or loaded_catalog.get("contact_scoped") is not True:
                    raise ValueError("Choose a phone contact first; no contact-specific conversation was loaded")
                if loaded_catalog.get("contact_id")!=loaded_contact_id:
                    raise ValueError("Contact mismatch; reload from the phone")
                allowed={row["thread_id"] for row in loaded_catalog["conversations"]}
                if not selected.issubset(allowed):
                    raise ValueError("Selected thread is outside this contact; reload contact")
            config=usb_bridge.options(sms=sms.get(),mms=mms.get(),
                    media=media.get(),threads=plan["threads"],
                    all_threads=plan["all_threads"],case=case.get(),
                    contact_id=loaded_contact_id if choice=="contact" else None,
                    **chosen_range)
            destination_folder=folder()
            included={row["thread_id"] for row in loaded_catalog.get("conversations",[])}
            if choice!="all":included=set(plan["threads"])
            totals={
                "sms":sum(int(row.get("sms_count",0)) for row in
                          loaded_catalog["conversations"] if row["thread_id"] in included),
                "mms":sum(int(row.get("mms_count",0)) for row in
                          loaded_catalog["conversations"] if row["thread_id"] in included),
            }
        except Exception as exc:
            messagebox.showerror("Cannot acquire",str(exc));return
        if choice=="all" and not messagebox.askyesno(
                "Confirm full acquisition",
                f"Acquire ALL {plan['count']} accessible conversations in the loaded date "
                "and SMS/MMS scope? This can include sensitive messages and substantial "
                "attachments. The phone will re-read the provider at acquisition time.",
                default="no",parent=window):
            return
        progress_totals.update(totals)
        start_progress("Starting USB acquisition — preparing phone request")
        status.set("Requesting "+("all available" if choice=="all" else "selected")+
                   " message-provider records from the authorized phone...")
        def work():
            emit("stage","Checking phone permissions and RCS access")
            permission_state=restricted_rcs.probe(value)
            emit("stage","Phone is preparing the selected message export")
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
                emit("stage","Transferring and verifying the evidence ZIP over USB")
                emit("status","Reading SHA-256-verified private ZIP from phone directly over USB...")
                out=usb_bridge.receive(value,result["filename"],result["sha256"],
                                       destination_folder,verify,
                                       permission_context=permission_state)
                emit("stage","Building two readable reports and court evidence package")
                try:
                    package=export_case_package(out[0],destination_folder,out[3],
                        progress=lambda phase:emit("stage",phase))
                except Exception as packaging_error:
                    # The original ZIP is already independently verified and
                    # stays intact even when derived packaging fails.
                    emit("acquired",out)
                    emit("package_error",str(packaging_error))
                    return
                emit("acquired",out)
                emit("case_package",package)
                return
            raise TimeoutError("Phone acquisition exceeded one hour; inspect phone and use Cancel if needed.")
        background(work)
    def cancel():
        if not working or not current_job:
            messagebox.showinfo("No active phone job",
                                "The phone has not accepted an acquisition job to cancel.")
            return
        cancel_button.configure(state="disabled")
        progress_stage("Cancellation requested — waiting for phone to stop")
        try:device_serial=serial_required()
        except Exception as exc:messagebox.showerror("Phone needed",str(exc));return
        def worker():
            try:
                usb_bridge.cancel(device_serial)
                emit("status","Cancellation requested. Incomplete exports are not valid evidence.")
            except Exception as exc:emit("error",exc)
        threading.Thread(target=worker,daemon=True).start()
    def present(path,meta,rows,digest):
        nonlocal archive,source_hash,manifest,acquired,case_package_path
        archive=Path(path);source_hash=digest;manifest=meta;acquired=rows
        case_package_path=None
        open_package_button.configure(state="disabled")
        package_button.configure(state="normal" if archive.suffix.lower()==".zip" else "disabled")
        media_button.configure(state="normal" if archive.suffix.lower()==".zip" else "disabled")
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
    def open_package():
        if case_package_path is None or not case_package_path.is_dir():return
        try:
            if os.name=="nt":os.startfile(str(case_package_path))
            else:subprocess.Popen(["xdg-open",str(case_package_path)])
        except Exception as exc:
            messagebox.showerror("Open package",str(exc))

    def create_package():
        if archive is None or working or archive.suffix.lower()!=".zip":return
        try:destination_folder=folder()
        except Exception as exc:
            messagebox.showerror("Case destination",str(exc));return
        start_progress("Verifying source and preparing readable case package")
        def worker():
            result=export_case_package(archive,destination_folder,source_hash,
                progress=lambda phase:emit("stage",phase))
            emit("case_package",result)
        background(worker)

    def choose_media_export():
        """Independent image / video extraction from the previously verified ZIP."""
        if archive is None or working or archive.suffix.lower()!=".zip":return
        popup=tk.Toplevel(window)
        popup.title("Save MMS pictures and videos")
        popup.geometry("630x245")
        popup.minsize(560,235)
        popup.transient(window)
        popup.grab_set()
        ttk.Label(popup,text="Export individual, original MMS media files",
                  font=("TkDefaultFont",11,"bold")).pack(anchor="w",padx=14,pady=(12,6))
        ttk.Label(popup,text="No HTML search needed. Each acquired picture/video becomes "
                  "its own file, with SHA-256 hashes in a separate index.",
                  wraplength=595).pack(anchor="w",padx=14)
        mode=tk.StringVar(value="images")
        choices=ttk.Frame(popup);choices.pack(anchor="w",padx=14,pady=7)
        ttk.Radiobutton(choices,text="Pictures only",variable=mode,value="images").pack(side="left")
        ttk.Radiobutton(choices,text="Pictures and videos",variable=mode,value="both").pack(side="left",padx=18)
        location=tk.StringVar(value=str(folder()))
        pathrow=ttk.Frame(popup);pathrow.pack(fill="x",padx=14,pady=6)
        ttk.Label(pathrow,text="Save to").pack(side="left")
        ttk.Entry(pathrow,textvariable=location,state="readonly").pack(
            side="left",fill="x",expand=True,padx=8)
        def pick():
            location_candidate=filedialog.askdirectory(parent=popup,
                title="Choose folder for separately saved MMS pictures/videos",
                initialdir=location.get(),mustexist=True)
            if location_candidate:location.set(location_candidate)
        ttk.Button(pathrow,text="Browse…",command=pick).pack(side="right")
        def start():
            target=Path(location.get()).expanduser()
            if not target.is_dir():
                messagebox.showerror("Media folder","Choose an existing destination folder",parent=popup)
                return
            media_mode=mode.get()
            popup.destroy()
            start_progress("Verifying MMS source and extracting pictures/videos")
            def worker():
                location_out,count=export_media_files(
                    archive,target,mode=media_mode,expected_sha256=source_hash,
                    progress=lambda phase:emit("stage",phase))
                emit("media_saved",(location_out,count,media_mode))
            background(worker)
        footer=ttk.Frame(popup);footer.pack(fill="x",padx=14,pady=(10,10))
        ttk.Button(footer,text="Save individual files",command=start).pack(side="right")
        ttk.Button(footer,text="Cancel",command=popup.destroy).pack(side="right",padx=8)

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
        if archive is None or working:return
        try:
            destination=folder()/("Neverklear-"+case.get()+"-"+
                    datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")+
                    "-"+uuid.uuid4().hex[:6]+".pdf")
        except Exception as ex:messagebox.showerror("PDF destination",str(ex));return
        start_progress("Generating PDF from verified evidence")
        status.set("Generating readable PDF, with original ZIP SHA-256 verification...")
        def worker():
            digest=export_pdf(destination,manifest,acquired,source_hash,archive)
            emit("pdf",(destination,digest))
        background(worker)
    def poll():
        nonlocal loaded_catalog,working,current_job,loaded_scope,loaded_serial,loaded_case
        nonlocal loaded_contact_id,loaded_contact_name,case_package_path
        while True:
            try:kind,value=events.get_nowait()
            except queue.Empty:break
            if kind=="idle":
                working=False;load_button.configure(state="normal")
                load_contact_button.configure(state="normal")
                start_button.configure(state="normal")
                cancel_button.configure(state="disabled")
                cancel_button.pack_forget()
                if progress_active:
                    finish_progress("Operation ended without a verified result",False)
                    progress_detail.set("Check the status/error log before retrying.")
            elif kind=="stage":
                progress_stage(value)
            elif kind=="phone_contacts":
                rows,origin=value
                if origin!=serial.get():
                    status.set("Phone changed. Discarding the contact directory.")
                else:
                    status.set(f"Received {len(rows)} phone contacts only. Select one to load its conversations.")
                    show_phone_contacts(rows,origin)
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
                loaded_contact_id=None
                loaded_contact_name=None
                selected.clear()
                authorization.set(False)
                source_label.set("RCS permissions changed. Load ALL or ONE contact again.")
                display_rows()
                rcs_status.set("RCS provider access: "+
                    ("enabled" if after["explicitly_allowed"] else "OS default"))
                status.set("Android restricted-message AppOp "+
                    ("enabled" if allowed else "restored to OS default")+
                    ". Prior catalog and selections cleared; reload conversations.")
            elif kind=="catalog":
                try:
                    current_range=range_scope()
                except ValueError:
                    current_range=None
                if value[4]!=serial.get() or value[5]!=case.get() or value[2]!=(
                        current_range,sms.get(),mms.get()):
                    status.set("Phone, case or date range changed during loading. Catalog discarded.")
                    continue
                loaded_catalog=value[0]
                loaded_scope=value[2]
                loaded_serial=value[4]
                loaded_case=value[5]
                loaded_contact_id=value[6]
                loaded_contact_name=value[7]
                restricted_probe_cache[value[4]]=value[3]
                set_acquisition_mode("contact" if loaded_contact_id else "all",
                                     loaded_contact_name)
                if loaded_contact_id:
                    selected.update(row["thread_id"] for row in loaded_catalog["conversations"])
                display_rows()
                reconciliation=loaded_catalog.get("catalog_normalization",{})
                duplicates=reconciliation.get("duplicate_source_thread_rows",0)
                warning=(f" Reconciled {duplicates} repeated provider row(s); original catalog SHA-256 retained."
                         if duplicates else "")
                if reconciliation.get("inconsistent_preview_counts"):
                    warning+=" Provider preview counts disagreed; verify actual exported records."
                rcs_access="enabled" if value[3].get("explicitly_allowed") else "not enabled"
                rcs_status.set("RCS provider access: "+rcs_access)
                status.set((f"{len(loaded_catalog['conversations'])} matching conversations loaded for the chosen contact."
                            if loaded_contact_id else
                            f"{len(loaded_catalog['conversations'])} unique conversations loaded.")
                           +warning+f" Restricted-message access {rcs_access}. "
                           "SMS/MMS and accessible RCS-like rows may appear; individual transport and completeness unverified.")
            elif kind=="job":
                current_job=value
                cancel_button.configure(state="normal")
                if not cancel_button.winfo_manager():
                    cancel_button.pack(side="right",padx=4,before=start_button)
                progress_stage("Phone accepted acquisition job — exporting messages")
            elif kind=="progress":
                phase,sms_count,mms_count,parts=value
                progress_stage("Exporting on phone: "+str(phase))
                progress_detail.set(
                    f"SMS {int(sms_count):,} / ~{progress_totals['sms']:,} catalog rows • "
                    f"MMS {int(mms_count):,} / ~{progress_totals['mms']:,} catalog rows • "
                    f"media parts {int(parts):,} (estimates, not a percentage)")
                status.set(f"{phase}  |  SMS {sms_count} · MMS {mms_count} · Parts {parts} (working on phone)")
            elif kind=="status":status.set(value)
            elif kind=="acquired":
                present(*value)
                if progress_active:
                    finish_progress("Original evidence SHA-256 verified",True)
                    progress_detail.set(f"Verified original ZIP: {archive.name}")
            elif kind=="case_package":
                case_package_path=Path(value)
                open_package_button.configure(state="normal")
                finish_progress("Case package created — readable reports and evidence verified",True)
                progress_detail.set(f"Package ready: {case_package_path.name}")
                status.set("Readable files: Text_Messages.html and MMS_and_Pictures.html. "
                           "Evidence folder contains original ZIP, media, hashes, metadata and custody log. "
                           "Folder: "+str(case_package_path))
                messagebox.showinfo("Case package ready",
                                    "Two readable reports and the Evidence folder were saved to:\n"
                                    +str(case_package_path))
            elif kind=="media_saved":
                path,count,media_mode=value
                finish_progress("Individual MMS media saved and SHA-256 verified",True)
                progress_detail.set(f"Saved {count:,} individual files: {path}")
                status.set(f"Saved {count:,} MMS picture/video files to: {path}")
                if messagebox.askyesno("MMS media exported",
                      f"Saved {count:,} original media files to:\n{path}\n\n"
                      "Open this folder now?",parent=window):
                    try:
                        if os.name=="nt":os.startfile(str(path))
                        else:subprocess.Popen(["xdg-open",str(path)])
                    except Exception as exc:
                        messagebox.showerror("Open exported media",str(exc))
            elif kind=="package_error":
                finish_progress("Original ZIP verified; derived package failed",False)
                progress_detail.set(str(value)[:220])
                status.set("Original ZIP is verified and retained. Case package failed: "+str(value))
                messagebox.showerror("Case package failed",
                                     "Original evidence ZIP remains intact. "+str(value))
            elif kind=="pdf":
                path,digest=value
                if progress_active:
                    finish_progress("PDF export complete",True)
                    progress_detail.set(f"PDF saved and SHA-256 calculated: {path.name}")
                status.set("Derived PDF saved locally: "+str(path)+"  |  SHA-256 "+digest)
                messagebox.showinfo("PDF exported","Saved PDF:\n"+str(path))
            elif kind=="error":
                if progress_active:
                    finish_progress("Operation failed — no verified result produced",False)
                    progress_detail.set(str(value)[:240])
                status.set("Operation failed: "+str(value))
                messagebox.showerror("Mobile Forensics",str(value))
        window.after(130,poll)
    def show_about():
        messagebox.showinfo("About Neverklear Mobile Forensic Recovery",
            "NEVERKLEAR TECHNOLOGIES\nMobile Forensic Recovery 0.1.0-alpha\n\n"
            "Authorized Android logical acquisition with verified evidence, "
            "separate readable reports, and protected original source records.\n\n"
            "Theme selection affects display only.\n"
            "Support: https://www.neverklear.tech",parent=window)

    menubar=tk.Menu(window,tearoff=False)
    file_menu=tk.Menu(menubar,tearoff=False)
    file_menu.add_command(label="Open verified ZIP…      Ctrl+O",command=open_prior)
    file_menu.add_command(label="Choose case export folder…",command=choose_case_folder)
    file_menu.add_separator()
    file_menu.add_command(label="Create case package",command=create_package)
    file_menu.add_command(label="Save MMS pictures / videos…",command=choose_media_export)
    file_menu.add_command(label="Export full PDF report…",command=save_pdf)
    file_menu.add_command(label="Open case destination",command=open_folder)
    file_menu.add_separator()
    file_menu.add_command(label="Import separately authorized RCS JSON…",command=open_rcs)
    file_menu.add_separator()
    file_menu.add_command(label="Exit",command=window.destroy)
    menubar.add_cascade(label="File",menu=file_menu)
    view_menu=tk.Menu(menubar,tearoff=False)
    themes_menu=tk.Menu(view_menu,tearoff=False)
    for theme in THEMES:
        themes_menu.add_radiobutton(label=theme,variable=active_theme,
             value=theme,command=lambda name=theme:theme_controller.apply(name))
    view_menu.add_cascade(label="Themes",menu=themes_menu)
    view_menu.add_separator()
    view_menu.add_command(label="Acquire",command=lambda:navigation.select(acquire_tab))
    view_menu.add_command(label="Results & Export",command=lambda:navigation.select(review_tab))
    menubar.add_cascade(label="View",menu=view_menu)
    tools_menu=tk.Menu(menubar,tearoff=False)
    tools_menu.add_command(label="Open Android companion / permissions",command=open_phone)
    tools_menu.add_command(label="Manage RCS access",command=manage_rcs)
    tools_menu.add_separator()
    tools_menu.add_command(label="Select individual threads from loaded All",command=switch_to_manual)
    tools_menu.add_command(label="Restore full-thread acquisition mode",command=restore_full_scope)
    menubar.add_cascade(label="Tools",menu=tools_menu)
    help_menu=tk.Menu(menubar,tearoff=False)
    help_menu.add_command(label="Help / Neverklear website      F1",
             command=lambda:webbrowser.open("https://www.neverklear.tech"))
    help_menu.add_command(label="Quick start guide",command=show_getting_started)
    help_menu.add_separator()
    help_menu.add_command(label="About",command=show_about)
    menubar.add_cascade(label="Help",menu=help_menu)
    window.configure(menu=menubar)
    for menu in (menubar,file_menu,view_menu,themes_menu,tools_menu,help_menu):
        theme_controller.register_menu(menu)
    window.bind_all("<Control-o>",lambda _:open_prior())
    window.bind_all("<F1>",lambda _:webbrowser.open("https://www.neverklear.tech"))
    theme_controller.apply(active_theme.get(),persist=False)
    window.after(130,poll)
    window.after(1000,update_elapsed)
    if os.environ.get("NEVERKLEAR_UI_SMOKE") == "1":
        # Headless visual startup regression: exercises all three palettes,
        # tabs and Tk widgets, without touching ADB or any customer data.
        def smoke_ui():
            for theme in THEMES:
                theme_controller.apply(theme,persist=False)
                active_theme.set(theme)
                navigation.select(acquire_tab)
                navigation.select(review_tab)
                navigation.select(acquire_tab)
            # Validate progressive disclosure and real, visible acquisition
            # controls on compact laptop-sized windows, without any ADB data.
            for width,height in ((1100,720),(1250,780)):
                window.geometry(f"{width}x{height}")
                window.update_idletasks()
                assert len(navigation.tabs())==2
                assert start_button.winfo_ismapped(), "Acquire button hidden"
                assert table.winfo_height()>130, "Conversation table squeezed"
                assert not activity.winfo_ismapped(), "Idle progress wastes space"
                navigation.select(review_tab)
                window.update_idletasks()
                assert not review_activity.winfo_ismapped(), "Idle export progress wastes space"
                navigation.select(acquire_tab)
                assert not exact.winfo_ismapped(), "Custom dates visible by default"
            print("NEVERKLEAR_UI_THEME_SMOKE_OK",flush=True)
            window.destroy()
        window.after(250,smoke_ui)
    else:
        window.after(250,detect)
    window.mainloop()

if __name__=="__main__":
    main()
