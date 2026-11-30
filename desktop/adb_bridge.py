"""Explicit, read-only ADB handoff for an owner-authorized Android ZIP export.

No installs, hidden access, permission changes, role changes, or phone deletions.
"""
import hashlib
import json
from datetime import datetime,timezone
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import uuid

REMOTE = re.compile(r"^/(?:sdcard|storage/emulated/0)/(?:Download|Documents)/[A-Za-z0-9][A-Za-z0-9 ._-]{0,180}\.zip$", re.IGNORECASE)
DIGEST = re.compile(r"[A-Fa-f0-9]{64}\Z")
EXPORT_FILENAME = re.compile(r"neverklear-evidence-[0-9]{13,20}\.zip\Z", re.IGNORECASE)
EXPORT_DIRS = ("/sdcard/Download", "/sdcard/Documents")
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



def discover_exports(serial, adb=None, runner=subprocess.run):
    """Discover only named Neverklear exports in public device Download/Documents.

    Discovery never reads any ZIP content or initiates a transfer. The operator
    must explicitly select a resulting path and separately authorize its transfer.
    """
    if not isinstance(serial, str) or not SERIAL.fullmatch(serial):
        raise ValueError("Invalid device serial")
    adb = adb or adb_executable()
    if serial not in list_devices(adb=adb, runner=runner):
        raise RuntimeError("Selected device is not connected and authorized")
    found = set()
    for directory in EXPORT_DIRS:
        # Fixed, shell-quoted pattern: never use arbitrary user-supplied shell code.
        command = ("find " + directory +
                   " -maxdepth 1 -type f -name 'neverklear-evidence-*.zip' -print")
        try:
            proc = runner([adb, "-s", serial, "shell", command],
                          capture_output=True, text=True, timeout=30, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError("Cannot list exports on the selected phone") from exc
        if proc.returncode != 0:
            if directory.endswith("/Documents") and "no such file or directory" in proc.stderr.lower():
                continue
            raise RuntimeError("Failed to list phone exports in " + directory)
        for line in proc.stdout.splitlines():
            path = line.strip()
            if not path.startswith(directory + "/"):
                continue
            filename = path[len(directory)+1:]
            if EXPORT_FILENAME.fullmatch(filename):
                found.add(validate_remote(path))
            if len(found)>200:
                raise RuntimeError("Too many exports to display safely; archive older files first")
    # The Android app names ZIPs with epoch milliseconds; newest shown first.
    return sorted(found, key=lambda path:int(path.rsplit("/",1)[-1].split("-")[-1][:-4]), reverse=True)

def default_import_folder(environ=None, home=None):
    """Local, non-cloud-synced-by-default import location, not encrypted storage.

    This path is a convenience default. Operators must protect their case data.
    """
    env = os.environ if environ is None else environ
    user_home = Path.home() if home is None else Path(home)
    if os.name == "nt":
        base = env.get("LOCALAPPDATA") or str(user_home / "AppData" / "Local")
    else:
        base = env.get("XDG_DATA_HOME") or str(user_home / ".local" / "share")
    return Path(base).expanduser() / "Neverklear" / "ForensicImports"


def destination_for_export(folder, remote):
    """Derive workstation filename from validated, explicitly selected phone ZIP."""
    path = validate_remote(remote)
    filename = path.rsplit("/", 1)[-1]
    if not EXPORT_FILENAME.fullmatch(filename):
        raise ValueError("Select a timestamp-named Neverklear phone export")
    if not folder:
        raise ValueError("Select a protected workstation case folder")
    root = Path(folder).expanduser()
    if not root.is_absolute():
        raise ValueError("Workstation case folder must be an absolute local filesystem path")
    if root.exists() and not root.is_dir():
        raise ValueError("Workstation case path is not a directory")
    return root / filename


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


def device_sha256(serial, remote, adb, runner=subprocess.run):
    """Read the selected exported ZIP's SHA-256 on the phone via authorized ADB.

    This is a source-side transfer check, NOT a cryptographically attested
    acquisition receipt or a separate independent chain-of-custody witness.
    """
    command = "sha256sum " + shlex.quote(remote)
    try:
        proc = runner([adb, "-s", serial, "shell", command],
                      capture_output=True, text=True, timeout=900, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("Could not calculate source SHA-256 on the phone") from exc
    lines = proc.stdout.strip().splitlines()
    if proc.returncode != 0 or len(lines) != 1:
        raise RuntimeError("Unable to hash the selected phone ZIP; check its path and storage access")
    result = re.fullmatch(r"([A-Fa-f0-9]{64})\s+(.+)", lines[0])
    if result is None:
        raise RuntimeError("Android SHA-256 response was not valid")
    # Both command and filename are fixed to an explicitly validated Downloads/Documents ZIP.
    if result.group(2).strip() != remote:
        raise RuntimeError("Android hashed a different file than the selected ZIP")
    return result.group(1).lower()


def pull_verified(serial, remote, destination, expected_sha256, verify, adb=None, runner=subprocess.run):
    """Verify the phone-side and workstation ZIP hashes without manual entry.

    Optional expected_sha256 is independently acquired/entered, if available.
    """
    if not isinstance(serial, str) or not SERIAL.fullmatch(serial):
        raise ValueError("Invalid device serial")
    remote = validate_remote(remote)
    if expected_sha256 is not None and expected_sha256 != "":
        if not isinstance(expected_sha256, str) or not DIGEST.fullmatch(expected_sha256):
            raise ValueError("Independent SHA-256 must contain exactly 64 hex characters")
        expected_sha256 = expected_sha256.lower()
    else:
        expected_sha256 = None
    dest = Path(destination)
    sidecar = Path(str(dest) + ".transfer.json")
    if (dest.exists() or sidecar.exists() or not dest.parent.is_dir()
            or dest.name in ("", ".", "..")):
        raise ValueError("Select a new ZIP and transfer-log filename in an existing local directory")
    adb = adb or adb_executable()
    if serial not in list_devices(adb=adb, runner=runner):
        raise RuntimeError("Selected device not connected, online, or authorized")
    source_digest = device_sha256(serial, remote, adb, runner)
    if expected_sha256 is not None and source_digest != expected_sha256:
        raise ValueError("Phone ZIP SHA-256 differs from independently supplied digest")
    partial = dest.with_name("." + dest.name + ".partial-" + uuid.uuid4().hex)
    try:
        proc = runner([adb, "-s", serial, "pull", remote, str(partial)],
                      capture_output=True, text=True, timeout=900, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"ADB interrupted; inspect quarantined partial file: {partial}") from exc
    if proc.returncode != 0 or not partial.is_file():
        raise RuntimeError(f"ADB pull failed; inspect quarantined partial file if present: {partial}")
    if sha256_file(partial) != source_digest:
        raise ValueError(f"Phone/workstation SHA-256 mismatch. Do not use; quarantined transfer: {partial}")
    try:
        manifest, records, digest = verify(partial, source_digest)
    except Exception as exc:
        raise ValueError(f"ZIP validation failed. Quarantined transfer: {partial}") from exc
    try:
        os.link(partial, dest)  # atomic same-directory publication, never overwrites
        if sha256_file(dest) != digest:
            raise IOError("Published destination failed SHA-256 verification")
    except Exception as exc:
        raise RuntimeError(f"Atomic publication failed; quarantine the transfer at: {partial}") from exc
    try:
        with open(sidecar,"x",encoding="utf-8") as out:
            json.dump({"tool":"Neverklear authorized ADB handoff",
                       "workstation_utc":datetime.now(timezone.utc).isoformat(),
                       "adb_serial":serial,
                       "source_path":remote,
                       "destination_name":dest.name,
                       "source_sha256":source_digest,
                       "received_sha256":digest,
                       "phone_adb_sha256_matched":True,
                       "archive_entry_hashes_verified":True,
                       "independent_source_sha256":expected_sha256,
                       "external_source_hash_matched":expected_sha256 is not None,
                       "notes":"Phone-side and workstation hashes matched over ADB; this is a transfer integrity check, not independent acquisition attestation. Workstation clock and serial identity were not independently attested."},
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
