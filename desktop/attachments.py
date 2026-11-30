"""Extract only one hash-verified MMS payload from a previously verified ZIP."""
import hashlib
import os
from pathlib import Path
import re
import uuid
from zipfile import ZipFile
from adb_bridge import sha256_file

ENTRY = re.compile(r"mms/[0-9]+/parts/[0-9]+\.bin\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
MAX_SIZE = 20 * 1024**3


def export_attachment(archive, entry, destination, archive_sha256, entry_sha256):
    if not isinstance(entry,str) or not ENTRY.fullmatch(entry):
        raise ValueError("Only an explicit MMS binary part may be exported")
    for digest in (archive_sha256,entry_sha256):
        if not isinstance(digest,str) or not DIGEST.fullmatch(digest):
            raise ValueError("Invalid expected SHA-256")
    dest=Path(destination)
    if dest.exists() or not dest.parent.is_dir() or not dest.name:
        raise ValueError("Choose a new output path in an existing directory")
    if sha256_file(archive)!=archive_sha256:
        raise ValueError("Source ZIP changed since verification")
    partial=dest.with_name("."+dest.name+".partial-"+uuid.uuid4().hex)
    with ZipFile(archive) as z:
        info=z.getinfo(entry)
        if (info.file_size>MAX_SIZE or
            (info.file_size>1024*1024 and (info.compress_size==0 or info.file_size>info.compress_size*500)) or
            info.flag_bits & 1):
            raise ValueError("Unacceptable attachment size, ratio or encryption")
        digest=hashlib.sha256()
        with z.open(info) as source,open(partial,"xb") as out:
            for chunk in iter(lambda:source.read(1024*1024),b""):
                out.write(chunk)
                digest.update(chunk)
            out.flush()
            os.fsync(out.fileno())
    if digest.hexdigest()!=entry_sha256:
        raise ValueError(f"Attachment digest mismatch; quarantine temporary output: {partial}")
    if sha256_file(archive)!=archive_sha256:
        raise ValueError(f"Source ZIP changed during extraction; quarantine temporary output: {partial}")
    try:
        os.link(partial,dest)
        if sha256_file(dest)!=entry_sha256:
            raise IOError("Published attachment digest mismatch")
    except Exception as exc:
        raise RuntimeError(f"Attachment publication failed; quarantine file: {partial}") from exc
    try:partial.unlink()
    except OSError:pass
    return entry_sha256
