"""Shared path validation and cancellation primitives for Tandao File Intelligence."""
from __future__ import annotations

from pathlib import Path
import os

PROTECTED_NAMES = {
    "windows", "program files", "program files (x86)", "programdata",
    "$recycle.bin", "system volume information",
}


class ScanCancelled(Exception):
    """Cooperative cancellation signal shared by scan and metadata workers."""


def validate_root(root: Path) -> Path:
    raw = root.expanduser()
    # Check the user-supplied path before resolving; resolve() would hide a symlink root.
    if raw.is_symlink():
        raise ValueError("Choose an existing, non-symlink directory.")
    root = raw.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Choose an existing directory.")
    if root.parent == root or root == Path.home().resolve():
        raise ValueError("Choose a subfolder, not a filesystem or profile root.")
    # Reject protected system locations anywhere in the selected path, not only
    # when the protected directory itself is selected.
    if any(part.lower() in PROTECTED_NAMES for part in root.parts):
        raise ValueError("This directory is inside a protected Windows location.")
    if os.name == "nt" and root == Path(root.anchor):
        raise ValueError("Choose a subfolder, not a filesystem root.")
    return root
