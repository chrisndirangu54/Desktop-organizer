"""Privacy-preserving metadata search and relationship hints.

This module never opens file contents. Results are advisory and cannot mutate
files; callers must keep approval gates around any subsequent file operation.
"""
from __future__ import annotations

import os
import re
from decimal import Decimal, InvalidOperation
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from filesystem_safety import ScanCancelled, is_protected_directory_name, validate_root


@dataclass(frozen=True)
class FileMetadata:
    path: Path
    name: str
    suffix: str
    parent: str
    size: int
    mtime_ns: int
    is_directory: bool = False


@dataclass(frozen=True)
class Relationship:
    kind: str
    paths: tuple[Path, ...]
    explanation: str
    confidence: float


@dataclass(frozen=True)
class FolderRecommendation:
    folder: Path
    category: str
    file_count: int
    explanation: str


def collect_metadata(root: Path, cancel_event=None, progress=None) -> list[FileMetadata]:
    """Collect filesystem metadata only; skip symlinks and protected folders."""
    root = validate_root(root)
    records: list[FileMetadata] = []
    visited = 0
    for current, dirs, files in os.walk(root, topdown=True, followlinks=False):
        base = Path(current)
        dirs[:] = [d for d in dirs if not (base / d).is_symlink() and not is_protected_directory_name(d)]
        for name in files:
            if cancel_event is not None and cancel_event.is_set():
                raise ScanCancelled()
            path = base / name
            try:
                if path.is_symlink() or not path.is_file():
                    continue
                stat = path.stat(follow_symlinks=False)
                if not path.resolve(strict=True).is_relative_to(root):
                    continue
                records.append(FileMetadata(path, name, path.suffix.lower(), str(base),
                                            stat.st_size, stat.st_mtime_ns))
                visited += 1
                if progress is not None and (visited == 1 or visited % 25 == 0):
                    progress(visited, str(path))
            except (OSError, ValueError):
                continue
    return records


def parse_size_mib(value: str) -> int | None:
    """Convert a non-negative MiB input to an exact integer byte limit.

    Blank inputs mean no bound. Decimal parsing avoids floating-point rounding
    around exact byte boundaries.
    """
    if not value or not value.strip():
        return None
    try:
        mib = Decimal(value.strip())
    except InvalidOperation as exc:
        raise ValueError("Enter a valid size in MiB, or leave the field blank.") from exc
    if not mib.is_finite() or mib < 0:
        raise ValueError("File size limits must be finite, non-negative MiB values.")
    byte_count = int(mib * 1024 * 1024)
    return byte_count


def search_metadata(records: list[FileMetadata], query: str, suffix: str | None = None,
                    min_size: int | None = None, max_size: int | None = None) -> list[FileMetadata]:
    """Case-insensitive filename/path search with optional extension and byte-size filters."""
    if min_size is not None and min_size < 0:
        raise ValueError("Minimum file size cannot be negative.")
    if max_size is not None and max_size < 0:
        raise ValueError("Maximum file size cannot be negative.")
    if min_size is not None and max_size is not None and min_size > max_size:
        raise ValueError("Minimum file size cannot exceed maximum file size.")
    needle = query.strip().casefold()
    wanted_suffix = suffix.casefold() if suffix else None
    results = []
    for item in records:
        if needle and needle not in str(item.path).casefold():
            continue
        if wanted_suffix and item.suffix != (wanted_suffix if wanted_suffix.startswith(".") else "." + wanted_suffix):
            continue
        if min_size is not None and item.size < min_size:
            continue
        if max_size is not None and item.size > max_size:
            continue
        results.append(item)
    return sorted(results, key=lambda item: (item.name.casefold(), str(item.path).casefold()))


def _normalised_stem(path: Path) -> str:
    stem = path.stem.casefold()
    stem = re.sub(r"\s*\(\d+\)$", "", stem)
    stem = re.sub(r"[_\-.\s]+", " ", stem)
    return stem.strip()


def detect_relationships(records: list[FileMetadata], time_window_seconds: int = 300) -> list[Relationship]:
    """Detect shared-stem and same-folder temporal clusters without reading content."""
    by_stem: dict[str, list[FileMetadata]] = defaultdict(list)
    by_parent: dict[str, list[FileMetadata]] = defaultdict(list)
    for item in records:
        stem = _normalised_stem(item.path)
        if len(stem) >= 3:
            by_stem[stem].append(item)
        by_parent[item.parent].append(item)

    found: dict[tuple[str, tuple[str, ...]], Relationship] = {}
    for stem, group in by_stem.items():
        if len(group) > 1 and len({item.suffix for item in group}) > 1:
            paths = tuple(sorted((item.path for item in group), key=str))
            found[("shared-name", tuple(map(str, paths)))] = Relationship(
                "shared-name", paths,
                f"Files share the name stem '{stem}' but use different extensions.", 0.90,
            )
    for parent, group in by_parent.items():
        ordered = sorted(group, key=lambda item: item.mtime_ns)
        cluster: list[FileMetadata] = []
        for item in ordered:
            if cluster and (item.mtime_ns - cluster[-1].mtime_ns) / 1e9 > time_window_seconds:
                if len(cluster) >= 3:
                    paths = tuple(sorted((x.path for x in cluster), key=str))
                    key = ("time-cluster", tuple(map(str, paths)))
                    found[key] = Relationship("time-cluster", paths,
                        f"{len(paths)} files share a same-folder sequence; each adjacent modification gap is within {time_window_seconds} seconds (the total span may be longer).", 0.55)
                cluster = []
            cluster.append(item)
        if len(cluster) >= 3:
            paths = tuple(sorted((x.path for x in cluster), key=str))
            key = ("time-cluster", tuple(map(str, paths)))
            found[key] = Relationship("time-cluster", paths,
                f"{len(paths)} files share a same-folder sequence; each adjacent modification gap is within {time_window_seconds} seconds (the total span may be longer).", 0.55)
    return sorted(found.values(), key=lambda relation: (-relation.confidence, relation.kind, tuple(map(str, relation.paths))))


def recommend_folders(records: list[FileMetadata], minimum_files: int = 3) -> list[FolderRecommendation]:
    """Suggest grouping only when one extension category dominates a folder."""
    categories = {
        ".pdf": "Documents", ".doc": "Documents", ".docx": "Documents", ".txt": "Documents", ".md": "Documents",
        ".xls": "Spreadsheets", ".xlsx": "Spreadsheets", ".csv": "Spreadsheets",
        ".ppt": "Presentations", ".pptx": "Presentations",
        ".png": "Images", ".jpg": "Images", ".jpeg": "Images", ".gif": "Images", ".webp": "Images",
        ".mp4": "Video", ".mov": "Video", ".mkv": "Video",
        ".mp3": "Audio", ".wav": "Audio", ".flac": "Audio",
        ".glb": "3D models", ".stl": "3D models", ".obj": "3D models", ".3mf": "3D models",
        ".fbx": "3D models", ".blend": "3D models", ".step": "3D models", ".stp": "3D models",
        ".zip": "Archives", ".7z": "Archives", ".tar": "Archives",
        ".py": "Code", ".js": "Code", ".ts": "Code", ".html": "Code", ".css": "Code",
    }
    grouped: dict[tuple[str, str], int] = defaultdict(int)
    for item in records:
        category = categories.get(item.suffix)
        if category:
            grouped[(item.parent, category)] += 1
    recommendations = []
    for (parent, category), count in grouped.items():
        if count >= minimum_files:
            recommendations.append(FolderRecommendation(Path(parent), category, count,
                f"{count} files in this folder are classified as {category}; consider grouping them."))
    return sorted(recommendations, key=lambda item: (-item.file_count, str(item.folder), item.category))
