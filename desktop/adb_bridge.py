"""Explicit, read-only ADB handoff for an owner-authorized Android ZIP export.

No installs, hidden access, permission changes, role changes, or phone deletions.
"""
import hashlib
import json
from datetime import datetime,timezone
import os
from pathlib import Path
import re
import shutil
import subprocess
import uuid

REMOTE = re.compile(r"^/(?:sdcard|storage/emulated/0)/(?:Download|Documents)/[A-Za-z0-9][A-Za-z0-9 ._-]{0,180}\.zip$", re.IGNORECASE)
DIGEST = re.compile(r"[A-Fa-f0-9]{64}\Z")
SERIAL = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")


def adb_executable():
    for root in (os.environ.get("ANDROID_HOME"), os.environ.get("ANDROID_SDK_ROOT")):
        if root:
            for exe in ("adb.exe", "adb"):
                candidate = Path(root) / "platform-tools" / exe
                if candidate.is_file():
                    return str(candidate)
    found = shutil.which("adb")
    if not found:
        raise RuntimeError("ADB not found in Android SDK platform-tools or PATH")
    return found


def parse_devices(output):
    devices = []
    for line in output.splitlines():
        fields = line.split()
        if len(fields) >= 2 and SERIAL.fullmatch(fields[0]) and fields[1] == "device":
            devices.append(fields[0])
    return devices


def list_devices(adb=None, runner=subprocess.run):
    adb = adb or adb_executable()
    proc = runner([adb, "devices", "-l"], capture_output=True, text=True, timeout=20, check=False)
    if proc.returncode != 0:
        raise RuntimeError("ADB device enumeration failed")
    return parse_devices(proc.stdout)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_remote(remote):
    if not isinstance(remote, str) or len(remote) > 256 or not REMOTE.fullmatch(remote):
        raise ValueError("Choose an explicit ZIP in the phone's Download or Documents folder")
    if ".." in remote or "//" in remote:
        raise ValueError("Invalid remote path")
    return remote


def pull_verified(serial, remote, destination, expected_sha256, verify, adb=None, runner=subprocess.run):
    """Pull one named archive and atomically publish only after hash/schema validation."""
    if not isinstance(serial, str) or not SERIAL.fullmatch(serial):
        raise ValueError("Invalid device serial")
    remote = validate_remote(remote)
    if not isinstance(expected_sha256, str) or not DIGEST.fullmatch(expected_sha256):
        raise ValueError("Enter the SHA-256 displayed by the phone")
    expected_sha256 = expected_sha256.lower()
    dest = Path(destination)
    if dest.exists() or not dest.parent.is_dir() or dest.name in ("", ".", ".."):
        raise ValueError("Select a new file in an existing local directory")
    adb = adb or adb_executable()
    if serial not in list_devices(adb=adb, runner=runner):
        raise RuntimeError("Selected device not connected, online, or authorized")
    partial = dest.with_name("." + dest.name + ".partial-" + uuid.uuid4().hex)
    try:
        proc = runner([adb, "-s", serial, "pull", remote, str(partial)],
                      capture_output=True, text=True, timeout=900, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"ADB interrupted; inspect quarantined partial file: {partial}") from exc
    if proc.returncode != 0 or not partial.is_file():
        raise RuntimeError(f"ADB pull failed; inspect quarantined partial file if present: {partial}")
    if sha256_file(partial) != expected_sha256:
        raise ValueError(f"SHA-256 mismatch. Do not use; quarantined transfer: {partial}")
    try:
        manifest, records, digest = verify(partial, expected_sha256)
    except Exception as exc:
        raise ValueError(f"ZIP validation failed. Quarantined transfer: {partial}") from exc
    try:
        os.link(partial, dest)  # atomic same-directory publication, never overwrites
        if sha256_file(dest) != digest:
            raise IOError("Published destination failed SHA-256 verification")
    except Exception as exc:
        raise RuntimeError(f"Atomic publication failed; quarantine the transfer at: {partial}") from exc
    sidecar=Path(str(dest)+".transfer.json")
    try:
        with open(sidecar,"x",encoding="utf-8") as out:
            json.dump({"tool":"Neverklear authorized ADB handoff",
                       "workstation_utc":datetime.now(timezone.utc).isoformat(),
                       "adb_serial":serial,
                       "source_path":remote,
                       "destination_name":dest.name,
                       "source_sha256":expected_sha256,
                       "received_sha256":digest,
                       "archive_entry_hashes_verified":True,
                       "external_source_hash_matched":True,
                       "notes":"Derived workstation transfer log; workstation clock and serial identity were not independently attested."},
                      out,indent=2)
            out.flush()
            os.fsync(out.fileno())
    except Exception as exc:
        raise RuntimeError(f"ZIP verified but transfer log failed; preserve and inspect: {dest}") from exc
    try:
        partial.unlink()
    except OSError:
        pass
    return manifest, records, digest
