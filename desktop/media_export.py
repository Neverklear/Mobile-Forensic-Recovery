"""Save independently accessible MMS pictures/videos to a chosen local folder.

Every file is derived from an already verified Neverklear evidence ZIP. Never
rename, recompress, alter or overwrite the acquired binary or original archive.
"""
import csv
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import re
import shutil
import uuid
from zipfile import ZipFile

from adb_bridge import sha256_file
from export_permissions import create_export_staging_directory
from case_package import _MIME_EXTENSION, _PAYLOAD_ENTRY
from conversation_ui import moment, utc
from viewer import verify

MAX_MEDIA_PART_BYTES = 20 * 1024**3
# Common Android formats not needed for rendering HTML, but useful in Explorer.
EXTRA_EXTENSIONS = {
    "image/heic": ".heic", "image/heif": ".heif",
    "image/avif": ".avif", "video/quicktime": ".mov",
    "video/webm": ".webm", "video/3gpp2": ".3g2",
    "video/x-matroska": ".mkv",
}


def _date_name(record):
    try:
        ms = moment(record)
        if ms >= 0:
            return datetime.fromtimestamp(ms/1000, timezone.utc).strftime("%Y-%m-%d_%H-%M-%S_UTC")
    except (ValueError, OSError, OverflowError):
        pass
    return "Unknown_Date"


def _csv_text(value):
    """Treat phone-provided labels as data, not Excel spreadsheet formulas."""
    text = str(value or "")
    if text.lstrip(" \t\r\n").startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def export_media_files(source_zip, destination_folder, mode="images",
                       expected_sha256=None, progress=None):
    """Return (new_media_folder, exported_count), with no overwrite.

    mode='images' saves MMS image parts; mode='both' saves MMS image and video
    parts. Unavailable/inaccessible MMS parts are recorded as skipped rather
    than synthesized. Source ZIP is always verified before and after copying.
    """
    if mode not in ("images", "both"):
        raise ValueError("Choose pictures only or pictures plus videos")
    original = Path(source_zip)
    parent = Path(destination_folder).expanduser()
    if not original.is_file() or not parent.is_dir():
        raise ValueError("Choose an existing verified ZIP and a destination folder")
    manifest, records, source_digest = verify(original, expected_sha256)
    if manifest.get("source_kind") == "external_rcs_interchange":
        raise ValueError("Standalone media export requires a verified SMS/MMS ZIP")
    if progress:
        progress("Original ZIP and internal media entry hashes verified")
    candidates = []
    skipped = []
    seen = set()
    for record in records:
        if record.get("source") != "mms":
            continue
        for part in record.get("_parts", []):
            if not isinstance(part, dict):
                continue
            mime = str(part.get("ct") or "").lower().split(";",1)[0].strip()
            is_image = mime.startswith("image/")
            is_video = mime.startswith("video/")
            if not (is_image or (mode=="both" and is_video)):
                continue
            entry = part.get("payload_entry")
            info = {"thread_id": str(record.get("thread_id", "Unknown")),
                    "message_utc": utc(record), "mime": mime,
                    "device_filename_unverified": _csv_text(part.get("fn") or part.get("name")),
                    "source_entry": entry or "(not captured)",
                    "payload_status": str(part.get("payload_status") or "unavailable")}
            if (part.get("payload_status") != "stream_copied"
                    or not isinstance(entry, str) or not _PAYLOAD_ENTRY.fullmatch(entry)):
                skipped.append(info)
                continue
            if entry in seen:
                continue
            if entry not in manifest.get("entry_sha256", {}):
                raise ValueError("Missing source entry digest: " + entry)
            seen.add(entry)
            candidates.append((record, part, entry, mime, info))
    if not candidates:
        raise ValueError(
            "No acquired MMS picture" + ("/video" if mode=="both" else "") +
            " files were available. Check that MMS media was included in the acquisition; "
            f"{len(skipped)} matching parts were unavailable or excluded.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    base = ("MMS_Pictures_and_Videos_" if mode=="both" else "MMS_Pictures_") + stamp
    target = parent / (base + "_" + uuid.uuid4().hex[:8])
    partial = parent / ("." + target.name + ".partial")
    create_export_staging_directory(partial)
    try:
        exported = []
        with ZipFile(original, "r") as archive:
            for number, (record, part, entry, mime, details) in enumerate(candidates, 1):
                matched = _PAYLOAD_ENTRY.fullmatch(entry)
                extension = _MIME_EXTENSION.get(mime, EXTRA_EXTENSIONS.get(mime, ".bin"))
                name = (_date_name(record) + "_Thread-" +
                        str(record.get("thread_id", "Unknown")) +
                        "_MMS-" + matched.group(1) + "_Part-" + matched.group(2) +
                        extension)
                # The thread ID is provider data; a safe file name must never
                # contain separators or user-supplied original filenames.
                if not re.fullmatch(r"[A-Za-z0-9_.-]{1,220}", name):
                    raise ValueError("Invalid source thread identifier for media filename")
                destination = partial / name
                expected = manifest["entry_sha256"][entry]
                zip_info = archive.getinfo(entry)
                if (zip_info.flag_bits & 1 or zip_info.file_size > MAX_MEDIA_PART_BYTES
                        or (zip_info.file_size > 1024**2 and
                            (zip_info.compress_size == 0 or
                             zip_info.file_size > zip_info.compress_size * 500))):
                    raise ValueError("Unsafe MMS attachment size or compression ratio")
                if progress:
                    progress(f"Saving picture/video {number:,} of {len(candidates):,}")
                digest = hashlib.sha256()
                with archive.open(entry) as stream, open(destination, "xb") as output:
                    for chunk in iter(lambda: stream.read(1024**2), b""):
                        output.write(chunk)
                        digest.update(chunk)
                    output.flush()
                    os.fsync(output.fileno())
                if digest.hexdigest() != expected or sha256_file(destination) != expected:
                    raise ValueError("Photo/video failed SHA-256 verification: " + entry)
                details["file_name"] = name
                details["sha256"] = expected
                details["size_bytes"] = zip_info.file_size
                exported.append(details)
        with open(partial / "Media_Export_Index.csv", "x", newline="", encoding="utf-8-sig") as stream:
            columns = ("file_name", "message_utc", "thread_id", "mime",
                       "size_bytes", "sha256", "source_entry",
                       "device_filename_unverified", "payload_status")
            writer = csv.DictWriter(stream, fieldnames=columns)
            writer.writeheader()
            for row in exported:
                writer.writerow({key: row.get(key, "") for key in columns})
        with open(partial / "Skipped_Media.csv", "x", newline="", encoding="utf-8-sig") as stream:
            columns = ("message_utc", "thread_id", "mime", "source_entry",
                       "device_filename_unverified", "payload_status")
            writer = csv.DictWriter(stream, fieldnames=columns)
            writer.writeheader()
            for row in skipped:
                writer.writerow({key:row.get(key,"") for key in columns})
        (partial / "README.txt").write_text(
            "Neverklear independently saved MMS pictures/videos\n\n"
            f"Mode: {mode}. Saved files: {len(exported)}. "
            f"Unavailable/excluded matching parts: {len(skipped)}.\n"
            "Images/videos are the original provider-exported bytes, not transcoded.\n"
            "This folder is a derivative for personal access or investigation; "
            "the source ZIP remains separate and unchanged.\n"
            "All dates in file names are the message timestamps in UTC; "
            "they do not prove when the photo/video was taken.\n"
            "Media_Export_Index.csv maps each file to source entry, hash and thread ID.\n"
            "Skipped_Media.csv records unavailable/excluded matching media parts.\n"
            f"Source ZIP SHA-256: {source_digest}\n",
            encoding="utf-8")
        with open(partial / "SHA256SUMS.txt", "x", encoding="utf-8") as output:
            output.write("# SHA-256 of files in this derived export (except this inventory)\n")
            output.write("# Source ZIP SHA-256: " + source_digest + "\n")
            for file in sorted(partial.iterdir()):
                if file.is_file() and file.name != "SHA256SUMS.txt":
                    output.write(sha256_file(file) + "  " + file.name + "\n")
        if sha256_file(original) != source_digest:
            raise ValueError("Original evidence ZIP changed while exporting MMS media")
        partial.rename(target)
        return target, len(exported)
    except Exception:
        shutil.rmtree(partial, ignore_errors=True)
        raise
