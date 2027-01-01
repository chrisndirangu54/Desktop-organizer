"""Shared path validation and cancellation primitives for Tandao File Intelligence."""
from __future__ import annotations

from pathlib import Path
import os
import sys
import tempfile

PROTECTED_NAMES = {
    "windows", "program files", "program files (x86)", "programdata",
    "$recycle.bin", "system volume information",
}

MACOS_PROTECTED_ROOTS = (
    Path("/Applications"),
    Path("/Library"),
    Path("/System"),
    Path("/bin"),
    Path("/etc"),
    Path("/opt"),
    Path("/private/etc"),
    Path("/private/tmp"),
    Path("/private/var/db"),
    Path("/private/var/folders"),
    Path("/private/var/log"),
    Path("/private/var/root"),
    Path("/private/var/run"),
    Path("/private/var/tmp"),
    Path("/private/var/vm"),
    Path("/sbin"),
    Path("/usr"),
)
MACOS_ROOT_ONLY = (Path("/Users"), Path("/Volumes"), Path("/private"), Path("/private/var"))
MACOS_TEMP_ROOTS = (Path("/private/tmp"), Path("/private/var/folders"), Path("/private/var/tmp"))
LINUX_PROTECTED_ROOTS = (
    Path("/boot"),
    Path("/dev"),
    Path("/etc"),
    Path("/lib"),
    Path("/lib64"),
    Path("/opt"),
    Path("/proc"),
    Path("/root"),
    Path("/run"),
    Path("/sbin"),
    Path("/snap"),
    Path("/srv"),
    Path("/sys"),
    Path("/usr"),
    Path("/var"),
)
LINUX_ROOT_ONLY = (Path("/home"), Path("/media"), Path("/mnt"), Path("/tmp"))
LINUX_TEMP_ROOTS = (Path("/tmp"), Path("/var/tmp"))


class ScanCancelled(Exception):
    """Cooperative cancellation signal shared by scan and metadata workers."""


def is_protected_directory_name(name: str) -> bool:
    return os.name == "nt" and name.lower() in PROTECTED_NAMES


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
    if any(is_protected_directory_name(part) for part in root.parts):
        raise ValueError("This directory is inside a protected Windows location.")
    if os.name == "nt" and root == Path(root.anchor):
        raise ValueError("Choose a subfolder, not a filesystem root.")
    if sys.platform == "darwin":
        protected_roots = {
            path.resolve(strict=False)
            for path in (*MACOS_PROTECTED_ROOTS, *MACOS_ROOT_ONLY, Path.home() / "Library")
        }
        root_only = {path.resolve(strict=False) for path in MACOS_ROOT_ONLY}
        temp_roots = {path.resolve(strict=False) for path in MACOS_TEMP_ROOTS}
        temp_root = Path(tempfile.gettempdir()).resolve()
        is_user_temp_subfolder = temp_root in root.parents and any(
            temp_root == temp_parent or temp_parent in temp_root.parents
            for temp_parent in temp_roots
        )
        if any(
            root == protected or (protected not in root_only and protected in root.parents)
            for protected in protected_roots
        ) and not is_user_temp_subfolder:
            raise ValueError("This directory is inside a protected macOS location.")
    elif sys.platform.startswith("linux"):
        protected_roots = {path.resolve(strict=False) for path in (*LINUX_PROTECTED_ROOTS, *LINUX_ROOT_ONLY)}
        root_only = {path.resolve(strict=False) for path in LINUX_ROOT_ONLY}
        temp_roots = {path.resolve(strict=False) for path in LINUX_TEMP_ROOTS}
        temp_root = Path(tempfile.gettempdir()).resolve()
        is_user_temp_subfolder = temp_root in root.parents and any(
            temp_root == temp_parent or temp_parent in temp_root.parents
            for temp_parent in temp_roots
        )
        if any(
            root == protected or (protected not in root_only and protected in root.parents)
            for protected in protected_roots
        ) and not is_user_temp_subfolder:
            raise ValueError("This directory is inside a protected Linux location.")
    if root.parent != root and root.stat().st_dev != root.parent.stat().st_dev:
        raise ValueError("Choose a subfolder, not a filesystem root.")
    return root
