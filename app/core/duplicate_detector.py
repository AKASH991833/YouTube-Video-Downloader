"""Duplicate song/video detection. Pure functions, no Qt, no network.

Two items are duplicates when they share a video id, or when their normalised titles match
(so "Song - Artist (Official Video) HD" and "song artist lyrics" collapse to the same key)
and their durations are close (or unknown).
"""
from __future__ import annotations

import os
import re
import unicodedata
from dataclasses import dataclass

_BRACKETS = re.compile(r"[\(\[\{][^\)\]\}]*[\)\]\}]")
_NOISE = re.compile(
    r"\b(official|video|audio|music|lyrics?|lyrical|full|song|hd|hq|4k|1080p|720p|remastered|remaster|"
    r"mv|m/v|visualizer|visualiser|with|new|latest|hindi|version|ft|feat|featuring)\b")
_NONWORD = re.compile(r"[^\w\s]", re.UNICODE)
DURATION_TOLERANCE = 3  # seconds


def normalize_title(title: str) -> str:
    t = unicodedata.normalize("NFKC", title or "").lower()
    t = _BRACKETS.sub(" ", t)
    t = _NOISE.sub(" ", t)
    t = _NONWORD.sub(" ", t.replace("_", " "))
    words = sorted(w for w in t.split() if w)  # order-insensitive: "Artist - Song" == "Song - Artist"
    return " ".join(words)


@dataclass
class Duplicate:
    reason: str  # video_id | title | in_batch | queued
    detail: str = ""


def durations_close(a: int | float | None, b: int | float | None, tol: int = DURATION_TOLERANCE) -> bool:
    if not a or not b:
        return True  # unknown duration: rely on the title alone
    return abs(float(a) - float(b)) <= tol


def find_duplicate(item: dict, *, history_rows: list[dict], queued_rows: list[dict], batch_seen: dict[str, int | None],
                   kind: str = "", check_files: bool = True) -> Duplicate | None:
    """item: {video_id, title, duration}. history_rows: dicts with video_id,title,duration,file_path,kind.
    queued_rows: active tasks (video_id,title). batch_seen: normalised-title -> duration for this batch (mutated)."""
    vid = item.get("video_id") or ""
    key = normalize_title(item.get("title", ""))
    dur = item.get("duration")
    for h in history_rows:
        if kind and h.get("kind") and h["kind"] != kind:
            continue
        if check_files and h.get("file_path") and not os.path.exists(h["file_path"]):
            continue  # the user deleted the file, so it may be downloaded again
        if vid and h.get("video_id") == vid:
            return Duplicate("video_id", h.get("title") or h.get("file_path") or "")
        if key and normalize_title(h.get("title", "")) == key and durations_close(dur, h.get("duration")):
            return Duplicate("title", h.get("title") or "")
    for q in queued_rows:
        if vid and q.get("video_id") == vid:
            return Duplicate("queued", q.get("title") or "")
        if key and normalize_title(q.get("title", "")) == key:
            return Duplicate("queued", q.get("title") or "")
    if key:
        if key in batch_seen and durations_close(dur, batch_seen[key]):
            return Duplicate("in_batch", item.get("title", ""))
        batch_seen[key] = dur
    return None
