"""Destination checks: permissions, free space, FAT32 limit, path safety, folder layout."""
from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import dataclass, field
from datetime import date

from .filename_manager import sanitize

FAT32_MAX = 4 * 1024**3 - 1


class UnsafePathError(ValueError):
    pass


@dataclass
class DestinationReport:
    ok: bool
    path: str
    free_bytes: int | None = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def ensure_within(base: str, candidate: str) -> str:
    """Resolve candidate and make sure it stays under base. Blocks '..' and absolute escapes."""
    base_r = os.path.realpath(base)
    cand_r = os.path.realpath(os.path.join(base_r, candidate))
    if os.path.commonpath([base_r, cand_r]) != base_r:
        raise UnsafePathError(f"path escapes the download folder: {candidate!r}")
    return cand_r


def free_space(path: str) -> int | None:
    p = path
    while p and not os.path.exists(p):
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    try:
        return shutil.disk_usage(p or ".").free
    except OSError:
        return None


def filesystem_name(path: str) -> str | None:
    """Best-effort filesystem type (Linux/macOS via /proc/mounts; Windows via ctypes)."""
    try:
        if os.name == "nt":
            import ctypes
            buf = ctypes.create_unicode_buffer(32)
            root = os.path.splitdrive(os.path.abspath(path))[0] + "\\"
            if ctypes.windll.kernel32.GetVolumeInformationW(root, None, 0, None, None, None, buf, 32):
                return buf.value
            return None
        best, fs = "", None
        real = os.path.realpath(path)
        with open("/proc/mounts") as fh:
            for line in fh:
                parts = line.split()
                if len(parts) > 2 and real.startswith(parts[1]) and len(parts[1]) > len(best):
                    best, fs = parts[1], parts[2]
        return fs
    except Exception:
        return None


def check_destination(path: str, needed_bytes: int | None = None, largest_file: int | None = None,
                      create: bool = False) -> DestinationReport:
    rep = DestinationReport(ok=True, path=path)
    if not path or "\x00" in path:
        rep.ok = False
        rep.errors.append("Destination folder is empty or invalid.")
        return rep
    if not os.path.isabs(path):
        rep.ok = False
        rep.errors.append("Destination must be a full path.")
        return rep
    root = os.path.splitdrive(path)[0] or os.sep
    if os.name == "nt" and root and not os.path.exists(root + "\\"):
        rep.ok = False
        rep.errors.append(f"Drive {root} is not connected.")
        return rep
    if not os.path.isdir(path):
        if create:
            try:
                os.makedirs(path, exist_ok=True)
            except OSError as e:
                rep.ok = False
                rep.errors.append(f"Cannot create folder: {e.strerror or e}")
                return rep
        else:
            rep.ok = False
            rep.errors.append("Folder does not exist.")
            return rep
    try:
        with tempfile.NamedTemporaryFile(dir=path, prefix=".ytdp_write_test_", delete=True):
            pass
    except OSError:
        rep.ok = False
        rep.errors.append("No permission to write to this folder.")
        return rep
    rep.free_bytes = free_space(path)
    if needed_bytes and rep.free_bytes is not None:
        if rep.free_bytes < needed_bytes:
            rep.ok = False
            rep.errors.append("Not enough free space for the selected downloads.")
        elif rep.free_bytes < needed_bytes * 1.2:
            rep.warnings.append("Free space is tight. Merging needs temporary room.")
    fs = (filesystem_name(path) or "").lower()
    if fs in ("fat32", "vfat", "msdos", "fat"):
        if largest_file is None or largest_file >= FAT32_MAX:
            rep.warnings.append("This drive is FAT32. Files over 4 GB cannot be saved on it. Use MKV on an NTFS or exFAT drive for large videos.")
    return rep


def layout_dir(base: str, *, playlist: str | None = None, channel: str | None = None, fmt: str | None = None,
               resolution: str | None = None, kind: str | None = None, by_date: bool = False,
               separate_av: bool = False, custom: str | None = None) -> str:
    """Build the sub-folder under base. Every component is sanitised, so nothing can escape base."""
    parts: list[str] = []
    if custom:
        parts.append(sanitize(custom))
    if separate_av and kind:
        parts.append("Audio" if kind == "audio" else "Video")
    if playlist:
        parts.append(sanitize(playlist))
    if channel:
        parts.append(sanitize(channel))
    if fmt:
        parts.append(sanitize(fmt.upper()))
    if resolution:
        parts.append(sanitize(resolution))
    if by_date:
        parts.append(date.today().isoformat())
    return ensure_within(base, os.path.join(*parts)) if parts else os.path.realpath(base)


def safe_remove_temp(path: str, app_temp_root: str) -> bool:
    """Delete only inside the application's own temp directory."""
    try:
        ensure_within(app_temp_root, os.path.relpath(os.path.realpath(path), os.path.realpath(app_temp_root)))
    except (UnsafePathError, ValueError):
        return False
    if os.path.realpath(path) == os.path.realpath(app_temp_root):
        return False
    try:
        if os.path.isdir(path):
            shutil.rmtree(path)
        elif os.path.exists(path):
            os.remove(path)
        return True
    except OSError:
        return False
