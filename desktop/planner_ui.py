"""Desktop planning UI for operator-reviewed SMS/MMS acquisitions.

Catalog contains only app-reported conversation/participant metadata.
No messages, RCS private data or Android provider bytes are read by this dialog.
"""
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from catalog import (read_catalog, describe_thread, make_request, save_request,
                     discover_phone_catalogs, pull_catalog, push_request)
from adb_bridge import default_import_folder

def launch_planner(root,serial,case_directory):
    window=tk.Toplevel(root)
    window.title("Neverklear — select conversations before acquisition")
    window.geometry("1050x720")
    window.minsize(850,600)
    catalog={}
    catalog_digest=""
    selected=set()
    last_request=None
    phone_catalog_path=tk.StringVar()
    phone_catalogs=tk.StringVar(value="")
    status=tk.StringVar(value="Start by saving a phone conversation catalog, then load or pull it here.")
    case_ref=tk.StringVar(value="No catalog loaded")
    days=tk.StringVar(value="Last 7 days")
    sms=tk.BooleanVar(value=True)
    mms=tk.BooleanVar(value=True)
    media=tk.BooleanVar(value=False)
    search=tk.StringVar(value="")
    results=queue.Queue()
    ttk.Label(window,text="Plan an authorized SMS/MMS acquisition",
              font=("TkDefaultFont",16,"bold")).pack(anchor="w",padx=16,pady=(12,2))
    ttk.Label(window,text="Catalogs contain thread IDs and participant names/numbers only. "
              "RCS-only Google Messages chats are not listed by this interface.",
              wraplength=970).pack(anchor="w",padx=16)
    header=ttk.LabelFrame(window,text="Step 1 · Get conversation catalog",padding=10)
    header.pack(fill="x",padx=12,pady=8)
    row=ttk.Frame(header);row.pack(fill="x")
    phone_list=ttk.Combobox(row,textvariable=phone_catalog_path,state="readonly",width=60,values=[])
    phone_list.pack(side="left",fill="x",expand=True,padx=5)
    def device():
        if not serial:
            raise ValueError("Select and detect an authorized phone in the main viewer first")
        return serial
    def folder():
        target=Path(case_directory).expanduser()
        if target==default_import_folder() and not target.is_dir():
            target.mkdir(parents=True,exist_ok=True)
        if not target.is_dir():
            raise ValueError("Choose an existing protected PC case folder in the main viewer")
        return target
    def worker(callback,action):
        status.set(action+"...")
        def go():
            try:results.put((callback,None))
            except Exception as ex:results.put((None,ex))
        threading.Thread(target=go,daemon=True).start()
        def check():
            try:payload,error=results.get_nowait()
            except queue.Empty:
                window.after(100,check)
                return
            if error is not None:
                status.set(action+" failed: "+str(error))
                messagebox.showerror("Planner operation failed",str(error),parent=window)
            else:
                try:payload()
                except Exception as ex:
                    status.set("Planner result rejected: "+str(ex))
                    messagebox.showerror("Planner error",str(ex),parent=window)
        window.after(100,check)
    def set_catalog(data,digest,where):
        nonlocal catalog,catalog_digest,last_request
        catalog=data;catalog_digest=digest;selected.clear();last_request=None
        case_ref.set(data["case_reference"])
        draw_rows()
        status.set(f"Loaded {len(data['conversations'])} SMS/MMS conversation records from {where}. "
                   "This does not prove that all conversations are listed.")
    def load_local():
        path=filedialog.askopenfilename(parent=window,title="Open protected conversation catalog",
                                        filetypes=[("Neverklear conversation catalog","*.json")])
        if not path:return
        try:
            obj,digest=read_catalog(path)
            set_catalog(obj,digest,Path(path).name)
        except Exception as ex:
            messagebox.showerror("Invalid conversation catalog",str(ex),parent=window)
    def find_phone_catalogs():
        try:serial_id=device()
        except Exception as ex:
            messagebox.showerror("Phone required",str(ex),parent=window);return
        status.set("Finding metadata-only catalogs on connected device...")
        def task():
            try:
                discovered=discover_phone_catalogs(serial_id)
                results.put((lambda:complete_find(discovered),None))
            except Exception as ex:results.put((None,ex))
        threading.Thread(target=task,daemon=True).start()
        poll_result("Phone catalog discovery")
    def poll_result(label):
        try:payload,error=results.get_nowait()
        except queue.Empty:
            window.after(100,lambda:poll_result(label));return
        if error is not None:
            status.set(label+" failed: "+str(error))
            messagebox.showerror(label,str(error),parent=window)
            return
        payload()
    def complete_find(paths):
        phone_list.configure(values=paths)
        phone_catalog_path.set("")
        status.set(f"Found {len(paths)} catalog(s). Choose one by filename (latest listed first).")
    def pull_selected_catalog():
        remote=phone_catalog_path.get()
        if not remote or remote not in phone_list["values"]:
            messagebox.showerror("Choose phone catalog","Select a listed metadata catalog.",parent=window)
            return
        if not messagebox.askyesno("Authorized metadata transfer",
            "Transfer this phone's conversation participants and optional contact names "
            "to the selected protected PC case directory? No message bodies are included.",
            parent=window):return
        try:
            serial_id=device();directory=folder()
        except Exception as ex:
            messagebox.showerror("PC folder/phone",str(ex),parent=window);return
        status.set("Pulling selected catalog with phone/local SHA-256 verification...")
        def task():
            try:
                local,data,digest=pull_catalog(serial_id,remote,directory)
                results.put((lambda:set_catalog(data,digest,local.name),None))
            except Exception as ex:results.put((None,ex))
        threading.Thread(target=task,daemon=True).start()
        poll_result("Phone catalog transfer")
    ttk.Button(row,text="Find phone catalogs",command=find_phone_catalogs).pack(side="left",padx=3)
    ttk.Button(row,text="Pull selected",command=pull_selected_catalog).pack(side="left",padx=3)
    ttk.Button(header,text="Or open local catalog JSON",command=load_local).pack(anchor="w",pady=5)
    ttk.Label(header,textvariable=case_ref).pack(anchor="e")
    main=ttk.LabelFrame(window,text="Step 2 · Check conversations to include",padding=9)
    main.pack(fill="both",expand=True,padx=12)
    filterrow=ttk.Frame(main);filterrow.pack(fill="x",pady=3)
    ttk.Label(filterrow,text="Filter by name / number / thread").pack(side="left")
    ttk.Entry(filterrow,textvariable=search).pack(side="left",fill="x",expand=True,padx=8)
    treeframe=ttk.Frame(main);treeframe.pack(fill="both",expand=True)
    tree=ttk.Treeview(treeframe,columns=("checked","thread","contacts"),show="headings",selectmode="browse")
    tree.heading("checked",text="Include")
    tree.heading("thread",text="Thread ID")
    tree.heading("contacts",text="Phone participants (saved labels are unverified)")
    tree.column("checked",width=70,anchor="center",stretch=False)
    tree.column("thread",width=100,stretch=False)
    tree.column("contacts",width=650)
    scrollbar=ttk.Scrollbar(treeframe,orient="vertical",command=tree.yview)
    tree.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right",fill="y")
    tree.pack(side="left",fill="both",expand=True)
    def draw_rows(*_):
        tree.delete(*tree.get_children())
        if not catalog:return
        query=search.get().casefold().strip()
        for row in catalog["conversations"]:
            ident=row["thread_id"]
            participants=describe_thread(row)
            if query and query not in (ident+" "+participants).casefold():continue
            tree.insert("","end",iid=ident,values=(
                "☑" if ident in selected else "☐",ident,participants))
    def toggle(event=None):
        row=tree.focus()
        if not row:return
        if row in selected:selected.remove(row)
        elif len(selected)<50:selected.add(row)
        else:
            messagebox.showerror("Selection limit","Choose no more than 50 conversation IDs.",parent=window)
            return
        tree.set(row,"checked","☑" if row in selected else "☐")
        selection_info.set(f"{len(selected)} conversations selected")
    tree.bind("<Double-1>",toggle)
    tree.bind("<Return>",toggle)
    search.trace_add("write",draw_rows)
    selection_info=tk.StringVar(value="0 conversations selected")
    ttk.Label(main,textvariable=selection_info).pack(anchor="e")
    scope=ttk.LabelFrame(window,text="Step 3 · Set acquisition scope",padding=9)
    scope.pack(fill="x",padx=12,pady=7)
    controls=ttk.Frame(scope);controls.pack(fill="x")
    ttk.Label(controls,text="Time range").pack(side="left")
    ttk.Combobox(controls,textvariable=days,state="readonly",width=19,values=(
        "Last 7 days","Last 30 days","Last 90 days","Last 365 days","All accessible dates")).pack(side="left",padx=7)
    ttk.Checkbutton(controls,text="SMS",variable=sms).pack(side="left",padx=9)
    ttk.Checkbutton(controls,text="MMS",variable=mms).pack(side="left",padx=9)
    ttk.Checkbutton(controls,text="Include MMS photos/videos (can be large)",
                    variable=media).pack(side="left",padx=9)
    actions=ttk.Frame(window);actions.pack(fill="x",padx=12,pady=6)
    def generate():
        nonlocal last_request
        try:
            if not catalog:raise ValueError("Load a phone catalog first")
            mapping={"Last 7 days":7,"Last 30 days":30,"Last 90 days":90,
                     "Last 365 days":365,"All accessible dates":0}
            request=make_request(catalog,catalog_digest,sorted(selected,key=int),
                                 mapping[days.get()],sms.get(),mms.get(),media.get())
            path,digest=save_request(folder(),request)
            last_request=path
            status.set(f"Request written: {path.name}; SHA-256 {digest}. "
                       "Send it to the Pixel, then approve it on the phone.")
        except Exception as ex:messagebox.showerror("Cannot plan export",str(ex),parent=window)
    def send():
        if not last_request or not last_request.is_file():
            messagebox.showerror("Request not saved","Generate the request first.",parent=window);return
        if not messagebox.askyesno("Send scope only to phone",
               "Send the selected thread IDs, date range and SMS/MMS/media settings to the phone? "
               "It will NOT export messages until you review and approve the request in the phone app.",
               parent=window):return
        try:serial_id=device()
        except Exception as ex:
            messagebox.showerror("Phone required",str(ex),parent=window);return
        status.set("Pushing metadata-only request to connected phone...")
        def task():
            try:
                remote=push_request(serial_id,last_request)
                results.put((lambda:status.set(
                    "Request copied to "+remote+". On phone tap Load desktop selection request, "
                    "confirm selections, check authorization, then choose export destination."),None))
            except Exception as ex:results.put((None,ex))
        threading.Thread(target=task,daemon=True).start()
        poll_result("Send acquisition request")
    ttk.Button(actions,text="Generate scoped request",command=generate).pack(side="left")
    ttk.Button(actions,text="Send request to Pixel (approval required)",command=send).pack(side="left",padx=10)
    ttk.Label(window,textvariable=status,wraplength=1000).pack(anchor="w",padx=15,pady=6)
    window.transient(root)
    return window
