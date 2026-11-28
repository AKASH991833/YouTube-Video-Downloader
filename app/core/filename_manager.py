"""Filename templates, serial numbering and Windows-safe names."""
from __future__ import annotations

import os
import re
import unicodedata
from dataclasses import dataclass, field

WIN_RESERVED = {
    "CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10)),
}
_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
MAX_COMPONENT = 150  # leave room for extension and "(2)" suffixes; Windows limit is 255

NUM_NONE = "none"
NUM_PLAYLIST = "playlist"  # original playlist position
NUM_CONTINUOUS = "continuous"  # 1..N over selected items only
NUM_CONTINUE_EXISTING = "continue_existing"


def sanitize(name: str, replacement: str = "_", max_len: int = MAX_COMPONENT) -> str:
    """Make one path component safe on Windows, macOS and Linux. Keeps Unicode (e.g. Hindi)."""
    name = unicodedata.normalize("NFC", name or "")
    name = _INVALID.sub(replacement, name)
    name = re.sub(r"\s+", " ", name).strip()
    name = name.rstrip(". ")  # Windows strips trailing dots/spaces
    if not name:
        name = "untitled"
    stem = name.split(".")[0].upper()
    if stem in WIN_RESERVED:
        name = "_" + name
    if len(name) > max_len:
        name = name[:max_len].rstrip(". ")
    return name


def format_number(n: int, padding: int = 3) -> str:
    return str(n).zfill(max(1, padding))


@dataclass
class NamingOptions:
    template: str = "{title}"
    numbering: str = NUM_NONE
    padding: int = 3
    start: int = 1
    separator: str = " - "
    prefix: str = ""
    suffix: str = ""
    case_insensitive_collisions: bool = True


@dataclass
class ItemInfo:
    title: str
    video_id: str = ""
    channel: str = ""
    artist: str = ""
    resolution: str = ""
    playlist_index: int | None = None
    playlist_title: str = ""
    upload_date: str = ""


_TOKEN = re.compile(r"\{(\w+)\}")
TEMPLATE_FIELDS = {
    "title", "serial", "channel", "artist", "resolution", "id", "playlist", "date",
}


def validate_template(template: str) -> list[str]:
    """Return a list of unknown tokens (empty list = valid)."""
    return [t for t in _TOKEN.findall(template) if t not in TEMPLATE_FIELDS]


def assign_serials(items: list[ItemInfo], opts: NamingOptions, existing_max: int = 0) -> list[int | None]:
    """Serial number for each selected item, in the order given."""
    if opts.numbering == NUM_NONE:
        return [None] * len(items)
    if opts.numbering == NUM_PLAYLIST:
        return [it.playlist_index for it in items]
    if opts.numbering == NUM_CONTINUE_EXISTING:
        base = existing_max + 1
        return [base + i for i in range(len(items))]
    return [opts.start + i for i in range(len(items))]


def build_name(item: ItemInfo, serial: int | None, opts: NamingOptions) -> str:
    tpl = opts.template or "{title}"
    values = {
        "title": item.title,
        "serial": format_number(serial, opts.padding) if serial is not None else "",
        "channel": item.channel,
        "artist": item.artist or item.channel,
        "resolution": item.resolution,
        "id": item.video_id,
        "playlist": item.playlist_title,
        "date": item.upload_date,
    }
    body = _TOKEN.sub(lambda m: values.get(m.group(1), ""), tpl)
    body = re.sub(r"(\s*-\s*){2,}", " - ", body).strip(" -")
    # Serial prefix is applied when numbering is on and the template has no {serial}.
    if serial is not None and "{serial}" not in tpl:
        body = f"{format_number(serial, opts.padding)}{opts.separator}{body}"
    body = f"{opts.prefix}{body}{opts.suffix}"
    return sanitize(body)


def _key(name: str, ci: bool) -> str:
    return name.lower() if ci else name


def unique_path(directory: str, stem: str, ext: str, taken: set[str] | None = None, ci: bool = True) -> str:
    """Never overwrite: add ' (2)', ' (3)'... until the name is free on disk and in `taken`."""
    taken = taken if taken is not None else set()
    ext = ext if ext.startswith(".") or not ext else "." + ext
    n = 1
    while True:
        cand = stem if n == 1 else f"{stem} ({n})"
        full = os.path.join(directory, cand + ext)
        k = _key(full, ci)
        if k not in taken and not _exists_ci(full, ci):
            taken.add(k)
            return full
        n += 1


def _exists_ci(full: str, ci: bool) -> bool:
    if os.path.exists(full):
        return True
    if not ci:
        return False
    d, base = os.path.split(full)
    try:
        return any(f.lower() == base.lower() for f in os.listdir(d or "."))
    except OSError:
        return False


def highest_serial_in(directory: str) -> int:
    """Highest leading number among existing files (for 'continue numbering')."""
    best = 0
    try:
        for f in os.listdir(directory):
            m = re.match(r"^(\d{1,6})\b", f)
            if m:
                best = max(best, int(m.group(1)))
    except OSError:
        pass
    return best


@dataclass
class Preview:
    names: list[str] = field(default_factory=list)


def plan_names(items: list[ItemInfo], ext: str, directory: str, opts: NamingOptions) -> list[str]:
    existing_max = highest_serial_in(directory) if opts.numbering == NUM_CONTINUE_EXISTING else 0
    serials = assign_serials(items, opts, existing_max)
    taken: set[str] = set()
    out = []
    for it, s in zip(items, serials):
        stem = build_name(it, s, opts)
        out.append(os.path.basename(unique_path(directory, stem, ext, taken, opts.case_insensitive_collisions)))
    return out
