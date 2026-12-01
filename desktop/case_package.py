"""Human-readable derived files plus an integrity-preserving court review package.

Input MUST be a verified Neverklear SMS/MMS ZIP. All output is derived; do not
replace or change the acquired archive or claim legal admissibility.
"""
import csv
import hashlib
from html import escape
import json
import os
from pathlib import Path
import re
import shutil
from datetime import datetime, timezone
from urllib.parse import quote
import uuid
from zipfile import ZipFile

from adb_bridge import sha256_file
from export_permissions import create_export_staging_directory
from conversation_ui import (
    addresses, labels_from_manifest, message_text, moment, outgoing,
    reference, sender, summarize_threads, utc, protocol,
)
from viewer import verify

_MIME_EXTENSION = {
    "image/jpeg": ".jpg", "image/png": ".png", "image/gif": ".gif",
    "image/webp": ".webp", "image/bmp": ".bmp", "image/tiff": ".tif",
    "video/mp4": ".mp4", "video/3gpp": ".3gp", "audio/amr": ".amr",
    "audio/mpeg": ".mp3", "audio/mp4": ".m4a", "text/x-vcard": ".vcf",
    "application/pdf": ".pdf",
}
_IMAGE_PREVIEW = {"image/jpeg", "image/png", "image/gif", "image/webp"}
_PAYLOAD_ENTRY = re.compile(r"mms/([0-9]+)/parts/([0-9]+)\.bin\Z")
_SAFE_CASE = re.compile(r"[^A-Za-z0-9_-]+")


def _esc(value):
    return escape(str(value), quote=True)


def _hash_copy(source, destination, expected_sha256):
    """Copy verified evidence without changing the original file."""
    digest = hashlib.sha256()
    with open(source, "rb") as incoming, open(destination, "xb") as outgoing_file:
        for piece in iter(lambda: incoming.read(1024 * 1024), b""):
            outgoing_file.write(piece)
            digest.update(piece)
        outgoing_file.flush()
        os.fsync(outgoing_file.fileno())
    if digest.hexdigest() != expected_sha256:
        raise ValueError("Source evidence hash changed during case packaging")
    if sha256_file(destination) != expected_sha256:
        raise ValueError("Evidence copy failed independent SHA-256 readback")


def _gps_from_exif(path):
    """Only explicitly embedded EXIF GPS coordinates; absence is unknown."""
    try:
        from PIL import Image
        with Image.open(path) as photo:
            exif = photo.getexif()
            gps = exif.get_ifd(34853) if exif else None
            if not gps:
                return None
            def degrees(values, ref):
                if not isinstance(values, (tuple, list)) or len(values) != 3:
                    return None
                decimal = float(values[0]) + float(values[1]) / 60 + float(values[2]) / 3600
                if isinstance(ref, bytes):
                    ref = ref.decode("ascii", "ignore")
                if ref not in ("N", "S", "E", "W"):
                    return None
                return -decimal if ref in ("S", "W") else decimal
            lat = degrees(gps.get(2), gps.get(1))
            lon = degrees(gps.get(4), gps.get(3))
            if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
                return None
            return {"latitude": round(lat, 7), "longitude": round(lon, 7),
                    "origin": "embedded EXIF GPS in copied media; unverified"}
    except (ImportError, OSError, ValueError, TypeError, ZeroDivisionError, OverflowError, KeyError):
        return None


def _page_start(title, manifest, source_sha, summary):
    style = """body{font:15px/1.55 system-ui,Arial,sans-serif;max-width:1050px;
    margin:24px auto;padding:0 20px;color:#17222d;background:#f7f9fc}
    header,.card{background:white;padding:18px 22px;border:1px solid #dce3eb;
    border-radius:8px;margin:14px 0}h1{margin:0 0 8px;font-size:26px}
    h2{margin:30px 0 12px;border-bottom:1px solid #aebccc;padding-bottom:6px}
    h3{font-size:17px}.muted{color:#56616e;font-size:13px}
    .message{white-space:pre-wrap;overflow-wrap:anywhere;margin:12px 0}
    .out{border-left:4px solid #496faf}.in{border-left:4px solid #438d7a}
    img{max-width:460px;max-height:350px;object-fit:contain;display:block;
    border:1px solid #ccd4dd;margin:10px 0}a{overflow-wrap:anywhere}
    code{overflow-wrap:anywhere}@media print{body{background:white}
    .card{break-inside:avoid}a{color:inherit}}"""
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<meta http-equiv='Content-Security-Policy' "
        "content=\"default-src 'none'; img-src 'self' file: data:; style-src 'unsafe-inline'\">"
        "<title>" + _esc(title) + "</title><style>" + style + "</style></head><body>"
        "<header><h1>" + _esc(title) + "</h1>"
        "<p><strong>Case:</strong> " + _esc(manifest.get("case_reference", "Not recorded")) +
        " · <strong>Device:</strong> " +
        _esc(str(manifest.get("manufacturer", "")) + " " + str(manifest.get("model", ""))) +
        "</p><p>" + _esc(summary) + "</p>"
        "<p class='muted'>Derived review file. Source ZIP SHA-256: <code>" + _esc(source_sha) +
        "</code>. Contact labels, time zones, source identity and completeness are not "
        "independently verified. See Evidence/ for original records and hashes.</p></header>"
    )


def human_message_time(record):
    """Readable workstation-local and UTC time. Epoch stays in original evidence."""
    milliseconds = moment(record)
    if milliseconds < 0:
        return "Time unavailable (raw source timestamp retained in Evidence ZIP)"
    try:
        instant = datetime.fromtimestamp(milliseconds / 1000, tz=timezone.utc)
        local = instant.astimezone()
        local_name = local.tzname() or local.strftime("%z") or "local"
        return (local.strftime("%B %d, %Y at %I:%M:%S %p") + " " +
                local_name + " (workstation local) | " +
                instant.strftime("%B %d, %Y at %I:%M:%S %p UTC"))
    except (OverflowError, OSError, ValueError):
        return "Time unavailable (raw source timestamp retained in Evidence ZIP)"


def _message_card(record, labels, media_map=None):
    time_label = human_message_time(record)
    direction = "Sent from device" if outgoing(record) else "Received / unknown direction"
    who = sender(record, labels)
    body = message_text(record) or "(No readable text supplied by this source record)"
    origin = record.get("_entry", "not recorded")
    html = ["<article class='card " + ("out" if outgoing(record) else "in") + "'>",
            "<h3>" + _esc(time_label) + " — " + _esc(direction) + "</h3>",
            "<p><strong>From:</strong> " + _esc(who) +
            " · <strong>Source:</strong> " + _esc(protocol(record)) + "</p>",
            "<div class='message'>" + _esc(body) + "</div>",
            "<p class='muted'>Source entry: <code>" + _esc(origin) +
            "</code>. Raw provider timestamp and units are retained in "
            "Evidence/Original_Acquisition.zip.</p>"]
    if media_map is not None:
        for part in record.get("_parts", []):
            if not isinstance(part, dict):
                continue
            ct = str(part.get("ct") or "unknown MIME")
            entry = part.get("payload_entry")
            state = str(part.get("payload_status", "unknown"))
            filename = part.get("fn") or part.get("name") or "(name not supplied)"
            html.append("<p><strong>Part:</strong> " + _esc(filename) +
                        " · " + _esc(ct) + " · " + _esc(state) + "</p>")
            if isinstance(entry, str) and entry in media_map:
                item = media_map[entry]
                link = quote("Evidence/Media/" + item["filename"], safe="/")
                html.append("<p><a href='" + link + "'>" +
                            "Open preserved media copy</a> · SHA-256: <code>" +
                            _esc(item["sha256"]) + "</code></p>")
                if item["mime"] in _IMAGE_PREVIEW:
                    html.append("<a href='" + link + "'><img loading='lazy' src='" +
                                link + "' alt='Acquired MMS image; metadata is unverified'></a>")
                if item.get("exif_gps"):
                    gps = item["exif_gps"]
                    html.append("<p>Embedded image EXIF GPS (unverified): " +
                                _esc(str(gps["latitude"])) + ", " +
                                _esc(str(gps["longitude"])) + "</p>")
            elif state not in ("inline_text",):
                html.append("<p class='muted'>Binary content not available in the "
                            "verified source ZIP; no file or location inferred.</p>")
    html.append("</article>")
    return "".join(html)


def _media_copies(zipfile, entry_hashes, records, media_dir):
    """Extract each archived MMS binary once, without using device filenames as paths."""
    media = {}
    ordered = []
    for record in records:
        if record.get("source") != "mms":
            continue
        for part in record.get("_parts", []):
            entry = part.get("payload_entry")
            if not isinstance(entry, str) or part.get("payload_status") != "stream_copied":
                continue
            match = _PAYLOAD_ENTRY.fullmatch(entry)
            if match is None or entry not in entry_hashes:
                raise ValueError("Unexpected media payload reference in verified archive")
            if entry in media:
                continue
            mime = str(part.get("ct") or "application/octet-stream").lower().split(";", 1)[0].strip()
            extension = _MIME_EXTENSION.get(mime, ".bin")
            name = "MMS_" + match.group(1) + "_Part_" + match.group(2) + extension
            destination = media_dir / name
            expected = entry_hashes[entry]
            digest = hashlib.sha256()
            with zipfile.open(entry) as source, open(destination, "xb") as output:
                for piece in iter(lambda: source.read(1024 * 1024), b""):
                    output.write(piece)
                    digest.update(piece)
                output.flush()
                os.fsync(output.fileno())
            if digest.hexdigest() != expected or sha256_file(destination) != expected:
                raise ValueError("MMS binary SHA-256 mismatch: " + entry)
            gps = _gps_from_exif(destination) if mime.startswith("image/") else None
            details = {
                "filename": name, "source_entry": entry, "sha256": expected,
                "mime": mime, "bytes": destination.stat().st_size,
                "original_name_unverified": part.get("fn") or part.get("name"),
                "exif_gps": gps,
            }
            media[entry] = details
            ordered.append(details)
    return media, ordered


def verify_case_package(folder):
    """Read and verify each file listed in SHA256SUMS, no path traversal."""
    package = Path(folder).resolve()
    inventory = package / "Evidence" / "SHA256SUMS.txt"
    if not inventory.is_file():
        raise ValueError("Evidence/SHA256SUMS.txt not found")
    lines = inventory.read_text(encoding="utf-8").splitlines()
    expected = {}
    for line in lines:
        if not line or line.startswith("#"):
            continue
        matched = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_./-]+)", line)
        if matched is None:
            raise ValueError("Invalid SHA256SUMS format")
        digest, relative = matched.groups()
        candidate = Path(relative)
        if candidate.is_absolute() or ".." in candidate.parts or relative in expected:
            raise ValueError("Unsafe or repeated hash inventory path")
        path = package.joinpath(*candidate.parts)
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(package):
            raise ValueError("Missing, unsafe or substituted evidence file: " + relative)
        expected[relative] = digest
    actual = {p.relative_to(package).as_posix() for p in package.rglob("*")
              if p.is_file() and p != inventory}
    if actual != set(expected):
        raise ValueError("Unexpected or missing files compared with SHA256SUMS")
    for relative, digest in sorted(expected.items()):
        if sha256_file(package.joinpath(*Path(relative).parts)) != digest:
            raise ValueError("SHA-256 mismatch: " + relative)
    # Full source ZIP verification includes internal manifest and entry hashes.
    original = package / "Evidence" / "Original_Acquisition.zip"
    if not original.is_file():
        raise ValueError("Original acquisition evidence not found")
    verify(original, expected["Evidence/Original_Acquisition.zip"])
    return {"files_verified": len(expected),
            "original_zip_sha256": expected["Evidence/Original_Acquisition.zip"],
            "inventory_sha256": sha256_file(inventory)}


def export_case_package(source_zip, case_folder, expected_sha256=None, progress=None):
    """Build two readable HTML files + Evidence folder. Return final directory.

    This deliberately accepts only verified Neverklear ZIPs, not unverified
    external RCS interchange data. Errors leave the original evidence intact.
    """
    source_zip = Path(source_zip)
    root = Path(case_folder)
    if not root.is_dir() or not source_zip.is_file():
        raise ValueError("Choose an existing case folder and verified acquisition ZIP")
    manifest, records, digest = verify(source_zip, expected_sha256)
    if manifest.get("source_kind") == "external_rcs_interchange":
        raise ValueError("External RCS interchange needs separate source verification")
    if progress:
        progress("Verified original archive and every internal entry hash")
    case = _SAFE_CASE.sub("_", str(manifest.get("case_reference") or "CASE")).strip("_")[:48] or "CASE"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    final = root / ("Case_" + case + "_" + stamp + "_" + uuid.uuid4().hex[:8])
    staging = root / ("." + final.name + ".partial")
    create_export_staging_directory(staging)
    try:
        evidence = staging / "Evidence"
        media_dir = evidence / "Media"
        media_dir.mkdir(parents=True)
        original = evidence / "Original_Acquisition.zip"
        _hash_copy(source_zip, original, digest)
        if progress:
            progress("Preserved byte-for-byte original ZIP; extracting verified MMS media")
        with ZipFile(original) as archive:
            media, media_details = _media_copies(
                archive, manifest["entry_sha256"], records, media_dir)
        labels = labels_from_manifest(manifest)
        # Many modern Google Messages conversations surface text as MMS/RCS-like
        # provider rows. A text-only report must not silently exclude them.
        text_records = [r for r in records if r.get("source") == "sms" or
                        (r.get("source") == "mms" and bool(message_text(r).strip()))]
        mms_records = [r for r in records if r.get("source") == "mms"]
        groups = [(tid, title) for tid, _, _, title in summarize_threads(records, labels)]
        def write_report(path, title, rows, include_media):
            by_thread = {}
            for record in rows:
                by_thread.setdefault(str(record.get("thread_id", "?")), []).append(record)
            with open(path, "x", encoding="utf-8", newline="\n") as output:
                output.write(_page_start(title, manifest, digest,
                    f"{len(rows):,} records · Times shown in workstation local time and UTC · Printable from a browser"))
                if not rows:
                    output.write("<p>No readable records of this source type were acquired.</p>")
                for tid, heading in groups:
                    if tid not in by_thread:
                        continue
                    output.write("<h2>Conversation " + _esc(tid) + " — " + _esc(heading) + "</h2>")
                    for record in sorted(by_thread[tid], key=moment):
                        output.write(_message_card(record, labels, media if include_media else None))
                output.write("</body></html>")
                output.flush()
                os.fsync(output.fileno())
        write_report(staging / "Text_Messages.html",
                     "Text Messages — SMS and Readable MMS/RCS-like Text", text_records, False)
        write_report(staging / "MMS_and_Pictures.html",
                     "MMS, Pictures and Available RCS-like Records", mms_records, True)
        if progress:
            progress("Writing evidence metadata, custody notes and SHA-256 inventory")
        with open(evidence / "Source_Manifest.json", "x", encoding="utf-8") as out:
            json.dump(manifest, out, indent=2, ensure_ascii=False)
        with open(evidence / "Media_Metadata.json", "x", encoding="utf-8") as out:
            json.dump({
                "source_zip_sha256": digest,
                "media": media_details,
                "location_note": "GPS is shown only if embedded EXIF was read. "
                  "Missing or unavailable GPS is not evidence of absence; EXIF may be modified. "
                  "Phone location or message origin was not independently acquired.",
            }, out, indent=2, ensure_ascii=False)
        sidecar = Path(str(source_zip) + ".transfer.json")
        if sidecar.is_file():
            shutil.copyfile(sidecar, evidence / "USB_Transfer_Audit.json")
        with open(evidence / "Chain_of_Custody.csv", "x", encoding="utf-8", newline="") as out:
            writer = csv.writer(out)
            writer.writerow(["UTC_timestamp", "event", "item", "SHA256",
                             "custodian_or_operator", "from", "to", "notes"])
            writer.writerow([datetime.now(timezone.utc).isoformat(),
                             "DERIVED_PACKAGE_CREATED", "Original_Acquisition.zip",
                             digest, "Not entered; examiner must identify", "",
                             "Case review folder",
                             "Automatically derived from verified source; "
                             "physical seizure and earlier custody not attested"])
        (evidence / "READ_ME_FIRST.txt").write_text(
            "NEVERKLEAR — EVIDENCE REVIEW PACKAGE\n\n"
            "The two HTML files in the parent folder are DERIVED reading copies, "
            "not the original source. Dates are displayed in readable local "
            "and UTC time; source epoch timestamps remain in the original ZIP. "
            "Text_Messages.html includes SMS plus "
            "any readable text from MMS/RCS-like provider records; those records "
            "also appear in MMS_and_Pictures.html to retain multimedia context. "
            "Open them locally in a browser and use Print "
            "to save a printable PDF if needed.\n\n"
            "Original_Acquisition.zip is the byte-for-byte verified source copy. "
            "Source_Manifest.json repeats original source metadata, including "
            "per-entry SHA-256 values. Media/ contains copies of binary MMS parts "
            "that existed in the verified source ZIP. Media_Metadata.json lists "
            "their hashes and available embedded EXIF GPS.\n\n"
            "SHA256SUMS.txt lists SHA-256 of every generated file except itself. "
            "Verify it before and after evidence transfers. The source ZIP was "
            "verified independently before and after copying.\n"
            "An independent technician with the Neverklear repo can run: "
            "python desktop/case_package.py <path-to-Case-folder>. "
            "Record the separate SHA-256 of SHA256SUMS.txt in your evidence log.\n\n"
            "Chain_of_Custody.csv provides a starting automated packaging event, "
            "not a fabricated chain of custody; investigators must complete all "
            "actual acquisition, possession, storage and transfer events. "
            "Preserve this package unchanged; complete custody details in a "
            "separate working log and store that log with its own hashes.\n\n"
            "IMPORTANT LIMITATIONS: This is a live logical Android provider "
            "acquisition, not a complete forensic image. Deleted data, private "
            "RCS stores, inaccessible media, location history and some metadata "
            "may be missing. Saved contact labels and any image EXIF locations "
            "are not independently authenticated. Hashes show integrity, not "
            "who authored messages, who held the phone, or legal admissibility. "
            "Retain the original source, examiner notes and USB audit separately.\n",
            encoding="utf-8")
        # Publish the inventory last: it deliberately excludes itself.
        all_files = sorted(p for p in staging.rglob("*") if p.is_file()
                           and p.name != "SHA256SUMS.txt")
        with open(evidence / "SHA256SUMS.txt", "x", encoding="utf-8", newline="\n") as out:
            out.write("# SHA-256 inventory (relative to case package root)\n")
            out.write("# The SHA256SUMS.txt file itself is excluded to avoid recursion.\n")
            for path in all_files:
                out.write(sha256_file(path) + "  " + path.relative_to(staging).as_posix() + "\n")
            out.flush()
            os.fsync(out.fileno())
        if sha256_file(source_zip) != digest:
            raise ValueError("Source ZIP changed during case-package generation")
        # No existing files or folders are overwritten.
        staging.rename(final)
        return final
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(
        description="Verify a Neverklear readable case folder against its SHA-256 inventory.")
    parser.add_argument("case_folder", help="Path to Case_... folder")
    args = parser.parse_args()
    try:
        result = verify_case_package(args.case_folder)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, "VERIFICATION FAILED: " + str(exc) + "\n")
    print("VERIFIED " + str(result["files_verified"]) + " packaged files")
    print("Original ZIP SHA-256: " + result["original_zip_sha256"])
    print("Inventory SHA-256: " + result["inventory_sha256"])
