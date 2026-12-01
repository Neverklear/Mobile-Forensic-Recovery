#!/usr/bin/env python3
"""Conservative tracked-source prepublication scanner.

Runs on the staged source tree, not a case/output folder. For private-history
or uploaded-release auditing also use a dedicated history/secret scanner.
"""
from pathlib import Path
import re
import subprocess
import sys

EXCLUDED = {".git", ".gradle", ".idea", ".venv", ".venv-build",
            "build", "dist", "__pycache__", ".pytest_cache"}
FORBIDDEN_DIRS = {"evidence", "cases", "case-data", "exports", "custody",
                  "private", "reports"}
FORBIDDEN_SUFFIXES = {".apk", ".aab", ".jks", ".keystore", ".p12",
                      ".pfx", ".pem", ".key", ".sqlite", ".sqlite3",
                      ".db", ".db-shm", ".db-wal", ".zip", ".csv"}
BINARY_ASSETS = {".png", ".ico", ".jpg", ".jpeg", ".webp"}
PATTERNS = [
    re.compile(rb"ghp_[A-Za-z0-9]{30,}"),
    re.compile(rb"github_pat_[A-Za-z0-9_]{30,}"),
    re.compile(rb"sk-(?:proj-)?[A-Za-z0-9_-]{28,}"),
    re.compile(rb"AIza[0-9A-Za-z_-]{30,}"),
    re.compile(rb"xox[baprs]-[A-Za-z0-9-]{25,}"),
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(rb'(?i)\b(?:password|secret_key|api_key)\s*[:=]\s*["\x27][^\n"\x27]{10,}["\x27]'),
]


def tracked(root):
    try:
        raw = subprocess.check_output(
            ["git", "-C", str(root), "ls-files", "-z"], stderr=subprocess.DEVNULL)
        return [root / f.decode("utf-8", "replace")
                for f in raw.split(b"\0") if f]
    except (OSError, subprocess.CalledProcessError):
        return [p for p in root.rglob("*") if p.is_file()]


def audit(root):
    root = Path(root).resolve()
    problems = []
    inspected = 0
    for path in tracked(root):
        relative = path.relative_to(root)
        if any(part in EXCLUDED for part in relative.parts):
            continue
        if path.is_symlink():
            problems.append(f"Review symbolic link: {relative}")
            continue
        if not path.is_file():
            continue
        if any(part.lower() in FORBIDDEN_DIRS for part in relative.parts):
            problems.append(f"Evidence folder present: {relative}")
            continue
        if path.suffix.lower() in FORBIDDEN_SUFFIXES or path.name.startswith(".env"):
            problems.append(f"Possible case or signing material: {relative}")
            continue
        if path.stat().st_size > 10 * 1024 * 1024:
            problems.append(f"Unexpected file > 10 MiB: {relative}")
            continue
        if path.suffix.lower() in BINARY_ASSETS:
            inspected += 1
            continue
        body = path.read_bytes()
        inspected += 1
        if b"\x00" in body:
            problems.append(f"Unexpected binary file: {relative}")
            continue
        for pattern in PATTERNS:
            if pattern.search(body):
                problems.append(f"Possible credential: {relative}")
                break
    for required in ("README.md", "SECURITY.md", "docs/PUBLIC_RELEASE.md"):
        if not (root / required).is_file():
            problems.append(f"Missing document: {required}")
    return inspected, problems


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    count, failures = audit(target)
    print(f"Prepublication scan: {count} source/assets checked")
    for issue in failures:
        print("BLOCKED:", issue)
    if failures:
        sys.exit(1)
    print("Snapshot source scan passed. Git history, CI logs, permissions, "
          "licensing and actual customer device validation need separate review.")
