"""Playlist model and selection operations (range, odd/even, first/last N, filters)."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class PlaylistEntry:
    index: int  # original 1-based playlist position
    video_id: str
    title: str
    channel: str = ""
    duration: int | None = None  # seconds
    available: bool = True
    status_note: str = ""  # e.g. "private", "deleted"
    downloaded: bool = False
    est_size: int | None = None
    selected: bool = False
    thumbnail: str = ""
    overrides: dict = field(default_factory=dict)  # per-video format overrides


def entries_from_info(info: dict, downloaded_ids: set[str] | None = None) -> list[PlaylistEntry]:
    """Build entries from a yt-dlp flat-playlist dict. Unavailable entries are kept and flagged."""
    downloaded_ids = downloaded_ids or set()
    out: list[PlaylistEntry] = []
    for i, e in enumerate(info.get("entries") or [], start=1):
        if not e:
            out.append(PlaylistEntry(i, "", "[unavailable]", available=False, status_note="unavailable"))
            continue
        title = e.get("title") or ""
        vid = e.get("id") or ""
        note = ""
        avail = True
        if title in ("[Private video]", "[Deleted video]") or e.get("availability") in ("private", "needs_auth", "premium_only"):
            avail = False
            note = "private" if "Private" in title or e.get("availability") == "private" else "deleted/restricted"
        thumb = e.get("thumbnail") or ""
        if not thumb and e.get("thumbnails"):
            thumb = e["thumbnails"][-1].get("url", "")
        out.append(PlaylistEntry(
            index=e.get("playlist_index") or i, video_id=vid, title=title or vid,
            channel=e.get("channel") or e.get("uploader") or "", duration=e.get("duration"),
            available=avail, status_note=note, downloaded=vid in downloaded_ids, thumbnail=thumb,
        ))
    return out


class Selection:
    def __init__(self, entries: list[PlaylistEntry]):
        self.entries = entries

    # --- basic ---
    def select_all(self):
        for e in self.entries:
            e.selected = True

    def deselect_all(self):
        for e in self.entries:
            e.selected = False

    def invert(self):
        for e in self.entries:
            e.selected = not e.selected

    def set(self, index: int, value: bool = True):
        for e in self.entries:
            if e.index == index:
                e.selected = value

    # --- patterns (operate on original playlist positions) ---
    def select_range(self, start: int, end: int, replace: bool = True):
        if start > end:
            start, end = end, start
        if replace:
            self.deselect_all()
        for e in self.entries:
            if start <= e.index <= end:
                e.selected = True

    def select_first(self, n: int, replace: bool = True):
        ordered = sorted(self.entries, key=lambda e: e.index)
        if replace:
            self.deselect_all()
        for e in ordered[: max(0, n)]:
            e.selected = True

    def select_last(self, n: int, replace: bool = True):
        ordered = sorted(self.entries, key=lambda e: e.index)
        if replace:
            self.deselect_all()
        if n > 0:
            for e in ordered[-n:]:
                e.selected = True

    def select_odd(self, replace: bool = True):
        if replace:
            self.deselect_all()
        for e in self.entries:
            if e.index % 2 == 1:
                e.selected = True

    def select_even(self, replace: bool = True):
        if replace:
            self.deselect_all()
        for e in self.entries:
            if e.index % 2 == 0:
                e.selected = True

    def select_available(self):
        for e in self.entries:
            e.selected = e.available

    def select_not_downloaded(self):
        for e in self.entries:
            e.selected = e.available and not e.downloaded

    def select_indexes(self, indexes: set[int]):
        for e in self.entries:
            e.selected = e.index in indexes

    # --- views ---
    def filtered(self, search: str = "", min_dur: int | None = None, max_dur: int | None = None,
                 availability: str = "all", sort: str = "position", reverse: bool = False) -> list[PlaylistEntry]:
        res = list(self.entries)
        s = search.strip().lower()
        if s:
            res = [e for e in res if s in e.title.lower() or s in e.channel.lower()]
        if min_dur is not None:
            res = [e for e in res if e.duration is not None and e.duration >= min_dur]
        if max_dur is not None:
            res = [e for e in res if e.duration is not None and e.duration <= max_dur]
        if availability == "available":
            res = [e for e in res if e.available]
        elif availability == "unavailable":
            res = [e for e in res if not e.available]
        keys = {
            "position": lambda e: e.index,
            "title": lambda e: e.title.lower(),
            "duration": lambda e: (e.duration is None, e.duration or 0),
        }
        res.sort(key=keys.get(sort, keys["position"]), reverse=reverse)
        return res

    def selected(self) -> list[PlaylistEntry]:
        return sorted((e for e in self.entries if e.selected), key=lambda e: e.index)

    def summary(self, free_bytes: int | None = None) -> dict:
        sel = self.selected()
        sizes = [e.est_size for e in sel if e.est_size]
        return {
            "total": len(self.entries),
            "selected": len(sel),
            "selected_duration": sum(e.duration or 0 for e in sel),
            "est_size": sum(sizes) if sizes else None,
            "est_size_complete": len(sizes) == len(sel),
            "unavailable": sum(1 for e in self.entries if not e.available),
            "previously_downloaded": sum(1 for e in self.entries if e.downloaded),
            "free_bytes": free_bytes,
        }


def parse_range_spec(spec: str, maximum: int) -> set[int]:
    """'1-5, 10, 20-25' -> {1..5,10,20..25}, clipped to 1..maximum. Raises ValueError on junk."""
    result: set[int] = set()
    for part in spec.replace(" ", "").split(","):
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            lo, hi = int(a), int(b)
            if lo > hi:
                lo, hi = hi, lo
            result.update(range(max(1, lo), min(maximum, hi) + 1))
        else:
            n = int(part)
            if 1 <= n <= maximum:
                result.add(n)
    return result
