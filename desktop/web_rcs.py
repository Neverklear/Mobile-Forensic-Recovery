"""Operator-controlled Google Messages for web capture into Neverklear.

This reads only rendered, owner-authorized web conversations in a browser
paired through Google's normal UI. It cannot decrypt app-private data or
independently certify protocol (RCS/SMS/MMS) or completeness.
"""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import queue
import re
import threading
import uuid

from rcs_import import import_rcs

CASE_ID=re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,63}$")
SCHEMA="neverklear.rcs.interchange.v1"
MAX_UNDATED=1000
MAX_JSON=50*1024*1024
WEB_ORIGIN="https://messages.google.com"

def browser_profile(case_id,base=None):
    if not isinstance(case_id,str) or not CASE_ID.fullmatch(case_id) or ".." in case_id:
        raise ValueError("Choose a valid case reference before browser pairing")
    if base is None:
        if os.name=="nt":
            base=Path(os.getenv("LOCALAPPDATA") or Path.home()/"AppData"/"Local")
        else:
            base=Path(os.getenv("XDG_DATA_HOME") or Path.home()/".local"/"share")
    return Path(base)/"Neverklear"/"WebPairing"/case_id

def safe_scope(config):
    if not isinstance(config,dict):raise ValueError("Date scope missing")
    start=config.get("since_ms")
    end=config.get("until_ms")
    if start is not None and (type(start)!=int or start<0):
        raise ValueError("Invalid start date")
    if end is not None and (type(end)!=int or end<0):
        raise ValueError("Invalid end date")
    if start is not None and end is not None and end<=start:
        raise ValueError("Through date must follow From date")
    clicks=config.get("max_clicks",80)
    if type(clicks)!=int or not 0<=clicks<=160:
        raise ValueError("Google Messages paging limit must be 0–160")
    return {"since_ms":start,"until_ms":end,"max_clicks":clicks}

def make_interchange(browser_result,case_id):
    browser_profile(case_id,base=Path("."))  # Validate case reference without file I/O.
    if not isinstance(browser_result,dict):
        raise ValueError("Web conversation response malformed")
    records=browser_result.get("records")
    coverage=browser_result.get("coverage")
    if not isinstance(records,list) or not 1<=len(records)<=20000:
        raise ValueError("No dated web messages to import")
    if not isinstance(coverage,dict) or coverage.get("transport_verified") is not False or (
        coverage.get("complete_history_verified") is not False):
        raise ValueError("Web provenance must explicitly declare unverified transport/completeness")
    label=browser_result.get("conversation_label")
    if not isinstance(label,str) or not 0<len(label)<=256:
        raise ValueError("Web conversation label missing")
    undecoded=browser_result.get("undated_observations",[])
    if not isinstance(undecoded,list) or len(undecoded)>MAX_UNDATED:
        raise ValueError("Invalid undated observation list")
    if any(not isinstance(row,dict) for row in undecoded):
        raise ValueError("Malformed undated observation")
    return {
        "schema":SCHEMA,
        "provenance":{
            "method":"authorized_manual_export",
            "source_tool":"Neverklear Google Messages paired-browser capture alpha",
            "source_description":"Explicit operator-selected conversation in paired Google Messages for web; historical pages loaded within selected date scope. Source text is from rendered web UI, not Android provider or private database. RCS vs SMS/MMS not independently determined.",
            "acquired_utc":datetime.now(timezone.utc).isoformat(),
            "case_reference":case_id,
            "conversation_label_unverified":label,
            "web_coverage":coverage,
            "transport":"unknown: web displays RCS, SMS and MMS",
            "independent_source_attestation":False,
            "media_bytes_acquired":False
        },
        "messages":records,
        "undated_observations_not_in_pdf":undecoded
    }

def store_interchange(browser_result,case_folder,case_id):
    folder=Path(case_folder).expanduser()
    if not folder.is_dir():
        raise ValueError("Choose an existing protected case folder")
    export=make_interchange(browser_result,case_id)
    contents=json.dumps(export,ensure_ascii=False,indent=2).encode("utf-8")
    if len(contents)>MAX_JSON:
        raise ValueError("Web transcript larger than the 50 MiB importer cap")
    path=folder/("neverklear-web-visible-"+uuid.uuid4().hex+".json")
    with path.open("xb") as output:
        output.write(contents)
        output.flush()
        os.fsync(output.fileno())
    # The existing strict importer verifies the raw file and source hash and
    # retains the source type as an external/unverified acquisition.
    manifest,records,digest=import_rcs(path)
    return path,manifest,records,digest,export["provenance"]["web_coverage"]

class WebRcsSession:
    """All Playwright browser operations stay on one worker thread.

    UI must communicate by commands and receive event callbacks; no tkinter
    objects are touched here. Chrome/Edge pairing is per case and persists in
    a separate local profile until its owner explicitly removes/unpairs it.
    """
    def __init__(self,event_callback,case_id,script_path=None):
        if not callable(event_callback):raise ValueError("Event callback required")
        self.case_id=case_id
        self.profile=browser_profile(case_id)
        self.script_path=Path(script_path or Path(__file__).with_name(
            "messages_web_extract.js"))
        self.script=self.script_path.read_text(encoding="utf-8")
        if not self.script.lstrip().startswith("/* Neverklear"):
            raise ValueError("Unexpected local web capture source")
        self.event=event_callback
        self.commands=queue.Queue()
        self.thread=threading.Thread(target=self._work,daemon=True,
                                     name="neverklear-messages-web")
        self.thread.start()

    def capture(self,options,case_folder):
        self.commands.put(("capture",safe_scope(options),str(case_folder)))

    def close(self):
        self.commands.put(("close",None,None))

    def _work(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.event("web_error",RuntimeError(
                "Google Messages web capture requires Playwright. Install with: "
                "python -m pip install playwright"))
            return
        try:
            self.profile.mkdir(parents=True,exist_ok=True)
            with sync_playwright() as browser:
                context=None
                errors=[]
                for channel in ("msedge","chrome"):
                    try:
                        context=browser.chromium.launch_persistent_context(
                            user_data_dir=str(self.profile),
                            channel=channel,headless=False,
                            accept_downloads=False,
                            viewport={"width":1250,"height":850})
                        break
                    except Exception as exc:
                        errors.append(channel+": "+type(exc).__name__)
                if context is None:
                    raise RuntimeError("Chrome or Microsoft Edge could not launch for the web capture. "
                                       "Close any previously opened Neverklear paired browser, "
                                       "or install current Edge/Chrome. "+", ".join(errors))
                try:
                    page=context.pages[0] if context.pages else context.new_page()
                    page.goto(WEB_ORIGIN+"/web",wait_until="domcontentloaded",timeout=30000)
                    self.event("web_ready",str(self.profile))
                    while True:
                        action,scope,folder=self.commands.get()
                        if action=="close":break
                        if action!="capture":continue
                        try:
                            pages=[p for p in context.pages if p.url.startswith(WEB_ORIGIN+"/")]
                            if not pages:
                                raise RuntimeError("Open a paired Google Messages for web conversation")
                            page=pages[-1]
                            if not page.url.startswith(WEB_ORIGIN+"/"):
                                raise RuntimeError("Google Messages browser navigated to another domain")
                            self.event("web_status",
                                "Loading older visible conversation messages within selected dates...")
                            observation=page.evaluate(self.script,scope)
                            data=store_interchange(observation,folder,self.case_id)
                            self.event("web_captured",data)
                        except Exception as exc:
                            self.event("web_error",exc)
                finally:
                    context.close()
                    self.event("web_closed",None)
        except Exception as exc:
            self.event("web_error",exc)
