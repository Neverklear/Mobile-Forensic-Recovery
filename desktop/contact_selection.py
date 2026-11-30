"""Contact-oriented selection over an authorized, date-scoped USB catalog.

This is an index of observed conversation participants, not an unfiltered dump
of the phone address book. Never infer that a display name proves identity.
"""
import re

def contact_index(catalog):
    people={}
    for row in catalog.get("conversations",[]):
        tid=row.get("thread_id")
        if not isinstance(tid,str) or not re.fullmatch(r"[1-9][0-9]{0,17}",tid):
            continue
        participants=row.get("participants",[])
        if not isinstance(participants,list):
            continue
        unique_addresses=set()
        for participant in participants:
            if not isinstance(participant,dict):
                continue
            address=participant.get("address")
            if not isinstance(address,str) or not address.strip():
                continue
            # De-duplicate numbers within the thread, not across conversations.
            unique_addresses.add(address.strip())
        for participant in participants:
            if not isinstance(participant,dict):
                continue
            address=participant.get("address")
            if not isinstance(address,str) or address.strip() not in unique_addresses:
                continue
            address=address.strip()
            unique_addresses.remove(address)
            name=participant.get("name")
            name=name.strip() if isinstance(name,str) else ""
            # Same contact name can appear on distinct unrelated contacts.
            # Keep numbers separate to prevent silent overcollection.
            key=(name.casefold(),address)
            if key not in people:
                people[key]={"name":name or "(unsaved number)","address":address,
                             "threads":set(),"group_threads":set()}
            people[key]["threads"].add(tid)
            if len([p for p in participants if isinstance(p,dict) and p.get("address")])>1:
                people[key]["group_threads"].add(tid)
    return sorted(people.values(),key=lambda item:(
        item["name"].casefold(),item["address"]))

def matching_contacts(index,term):
    term=term.casefold().strip()
    return [p for p in index if not term or term in
            (p["name"]+" "+p["address"]).casefold()]

def selected_contact_threads(index,indices,limit=50):
    if not indices:
        raise ValueError("Select at least one contact or phone number")
    ids=set()
    groups=set()
    for i in indices:
        if type(i) is not int or not 0<=i<len(index):
            raise ValueError("Invalid contact selection")
        ids.update(index[i]["threads"])
        groups.update(index[i]["group_threads"])
    if not ids:
        raise ValueError("No accessible conversations for selected contacts")
    if len(ids)>limit:
        raise ValueError(f"These contacts match {len(ids)} conversations; maximum is {limit}. Narrow the selection.")
    return sorted(ids,key=int),sorted(groups,key=int)
