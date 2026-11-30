"""Explicit scope plans for Android USB forensic acquisition.

Full-device conversation acquisition is intentional and distinct from an
empty selected-threads request. No silent fallback from contact to all.
"""
import re


def acquisition_plan(mode,catalog,selected):
    rows=catalog.get("conversations",[]) if isinstance(catalog,dict) else []
    known={r["thread_id"] for r in rows if isinstance(r,dict)
           and isinstance(r.get("thread_id"),str)
           and re.fullmatch(r"[1-9][0-9]{0,17}",r["thread_id"])}
    if not known:
        raise ValueError("No accessible conversations in the loaded date range")
    if mode=="all":
        return {"all_threads":True,"threads":None,"count":len(known)}
    if mode not in ("contact","manual"):
        raise ValueError("Choose All conversations, Contact, or Manual acquisition")
    ids=list(selected)
    if not ids:
        raise ValueError("Choose a contact or manually select a conversation first")
    if len(ids)>50:
        raise ValueError("Selected acquisition is limited to 50 conversation threads")
    if set(ids)-known:
        raise ValueError("Selection changed; refresh conversations")
    return {"all_threads":False,"threads":sorted(ids,key=int),"count":len(ids)}
