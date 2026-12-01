"""Create export folders without forcing restrictive Windows ACLs.

On Windows, Python 3.13+ treats mode=0o700 specially and may construct
a restrictive ACL that does not match the operator's chosen parent folder.
Ordinary Windows folder creation inherits the destination's ACL.

On POSIX platforms, keep the existing owner-only 0o700 protection.
Never modify parent permissions or use broad Everyone grants.
"""
import os
from pathlib import Path


def create_export_staging_directory(path, platform_name=None):
    """Create a new staging folder; fail if it exists, never change existing ACLs."""
    target = Path(path)
    platform = os.name if platform_name is None else platform_name
    if platform == "nt":
        target.mkdir()  # Inherit parent NTFS ACL, including Explorer user access.
    else:
        target.mkdir(mode=0o700)
    return target
