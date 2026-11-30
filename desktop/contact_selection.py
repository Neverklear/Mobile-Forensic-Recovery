"""Select accessible conversation threads by observed contact-number references.

This is an index of participants in the date-scoped USB message catalog,
not a device-wide address-book export or verification of anyone's identity.
"""
import re


def contact_index(catalog):
    """Return one unambiguous entry per *observed address*.

    A multi-address source row does not establish group membership; only
    explicitly confirmed group metadata may produce a group label.
    Conflicting saved names for the same address are exposed, never picked at
    random. Different phone numbers are never merged on display name alone.
    """
    contacts = {}
    for row in catalog.get("conversations", []):
        tid = row.get("thread_id")
        if not isinstance(tid, str) or not re.fullmatch(r"[1-9][0-9]{0,17}", tid):
            continue
        participants = row.get("participants", [])
        if not isinstance(participants, list):
            continue
        addresses = {}
        for person in participants:
            if not isinstance(person, dict):
                continue
            address = person.get("address")
            if not isinstance(address, str) or not address.strip():
                continue
            address = address.strip()
            raw_name = person.get("name")
            name = raw_name.strip() if isinstance(raw_name, str) else ""
            if address not in addresses:
                addresses[address] = set()
            if name:
                addresses[address].add(name)
        # Source MMS participants can include the handset's own number.
        # Multiple observed addresses alone are NOT proof of a group chat.
        is_group = row.get("group_conversation_confirmed") is True
        for address, names in addresses.items():
            if address not in contacts:
                contacts[address] = {"address": address, "names": set(),
                                     "threads": set(), "group_threads": set()}
            entry = contacts[address]
            entry["names"].update(names)
            entry["threads"].add(tid)
            if is_group:
                entry["group_threads"].add(tid)
    result = []
    for entry in contacts.values():
        names = sorted(entry.pop("names"), key=lambda value: (value.casefold(), value))
        if not names:
            label = "(unsaved number)"
        elif len({value.casefold() for value in names}) == 1:
            label = names[0]
        else:
            label = "Conflicting saved labels: " + " / ".join(names)
        entry["name"] = label
        entry["aliases"] = names
        result.append(entry)
    return sorted(result, key=lambda item: (item["name"].casefold(),
                                            item["address"]))


def matching_contacts(index, term):
    term = term.casefold().strip()
    return [entry for entry in index if not term or
            term in (entry["name"] + " " + entry["address"] + " " +
                     " ".join(entry.get("aliases", []))).casefold()]


def selected_contact_threads(index, indices, limit=50):
    if not indices:
        raise ValueError("Select at least one contact or phone number")
    ids = set()
    groups = set()
    for i in indices:
        if type(i) is not int or not 0 <= i < len(index):
            raise ValueError("Invalid contact selection")
        ids.update(index[i]["threads"])
        groups.update(index[i]["group_threads"])
    if not ids:
        raise ValueError("No accessible conversations for selected contacts")
    if len(ids) > limit:
        raise ValueError(f"These contacts match {len(ids)} conversations; "
                         f"maximum is {limit}. Narrow the selection.")
    return sorted(ids, key=int), sorted(groups, key=int)
