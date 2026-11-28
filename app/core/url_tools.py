"""URL validation, classification and de-duplication. Pure functions, no network."""
from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

YOUTUBE_HOSTS = {
    "youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be",
    "www.youtube-nocookie.com",
}
_VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_PLAYLIST_ID = re.compile(r"^[A-Za-z0-9_-]{10,60}$")

KIND_VIDEO = "video"
KIND_SHORT = "short"
KIND_PLAYLIST = "playlist"
KIND_VIDEO_IN_PLAYLIST = "video_in_playlist"
KIND_CHANNEL = "channel"
KIND_MUSIC = "music"
KIND_OTHER = "other"
KIND_INVALID = "invalid"


@dataclass(frozen=True)
class UrlInfo:
    original: str
    url: str
    kind: str
    video_id: str | None = None
    playlist_id: str | None = None
    error: str | None = None

    @property
    def valid(self) -> bool:
        return self.kind != KIND_INVALID

    @property
    def needs_choice(self) -> bool:
        """Video URL that also carries a playlist: the user must choose."""
        return self.kind == KIND_VIDEO_IN_PLAYLIST


def _clean(raw: str) -> str:
    return raw.strip().strip("<>\"'")


def classify(raw: str) -> UrlInfo:
    text = _clean(raw)
    if not text:
        return UrlInfo(raw, "", KIND_INVALID, error="empty")
    if any(c in text for c in ("\n", "\r", "\x00", " ", "\t")):
        return UrlInfo(raw, text, KIND_INVALID, error="contains whitespace or control characters")
    if "://" not in text:
        text = "https://" + text
    try:
        p = urlparse(text)
    except ValueError:
        return UrlInfo(raw, text, KIND_INVALID, error="unparseable")
    if p.scheme not in ("http", "https"):
        return UrlInfo(raw, text, KIND_INVALID, error="only http/https URLs are allowed")
    host = (p.hostname or "").lower()
    if not host or "." not in host:
        return UrlInfo(raw, text, KIND_INVALID, error="missing host")
    q = parse_qs(p.query)
    path = p.path or "/"
    vid = (q.get("v") or [None])[0]
    pl = (q.get("list") or [None])[0]
    if pl is not None and not _PLAYLIST_ID.match(pl):
        pl = None

    if host not in YOUTUBE_HOSTS:
        return UrlInfo(raw, text, KIND_OTHER)

    if host == "youtu.be":
        seg = path.strip("/").split("/")[0]
        if _VIDEO_ID.match(seg):
            kind = KIND_VIDEO_IN_PLAYLIST if pl else KIND_VIDEO
            return UrlInfo(raw, text, kind, seg, pl)
        return UrlInfo(raw, text, KIND_INVALID, error="bad youtu.be video id")

    music = host == "music.youtube.com"
    if path.startswith("/shorts/"):
        seg = path.split("/")[2] if len(path.split("/")) > 2 else ""
        if _VIDEO_ID.match(seg):
            return UrlInfo(raw, text, KIND_SHORT, seg)
        return UrlInfo(raw, text, KIND_INVALID, error="bad shorts id")
    if path.startswith(("/embed/", "/live/")):
        seg = path.split("/")[2] if len(path.split("/")) > 2 else ""
        if _VIDEO_ID.match(seg):
            return UrlInfo(raw, text, KIND_VIDEO, seg)
    if path == "/watch":
        if vid and _VIDEO_ID.match(vid):
            if pl:
                return UrlInfo(raw, text, KIND_VIDEO_IN_PLAYLIST, vid, pl)
            return UrlInfo(raw, text, KIND_MUSIC if music else KIND_VIDEO, vid)
        if pl:
            return UrlInfo(raw, text, KIND_PLAYLIST, None, pl)
        return UrlInfo(raw, text, KIND_INVALID, error="watch URL without a valid video id")
    if path == "/playlist":
        if pl:
            return UrlInfo(raw, text, KIND_PLAYLIST, None, pl)
        return UrlInfo(raw, text, KIND_INVALID, error="playlist URL without a list id")
    if path.startswith(("/@", "/channel/", "/c/", "/user/")):
        return UrlInfo(raw, text, KIND_CHANNEL)
    return UrlInfo(raw, text, KIND_INVALID, error="unsupported YouTube URL")


def canonical(info: UrlInfo, playlist: bool = False) -> str:
    """Stable key used for duplicate detection and downloading."""
    if info.kind == KIND_PLAYLIST or (playlist and info.playlist_id):
        return f"https://www.youtube.com/playlist?list={info.playlist_id}"
    if info.video_id:
        return f"https://www.youtube.com/watch?v={info.video_id}"
    return info.url


def parse_many(blob: str) -> list[str]:
    """Split pasted text (newlines, commas, spaces) into raw URL candidates."""
    parts = re.split(r"[\s,;]+", blob or "")
    return [p for p in parts if p]


def parse_import_file(text: str) -> list[str]:
    """TXT (one per line) or CSV (any column that looks like a URL). Comments with # ignored."""
    out: list[str] = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        for cell in re.split(r"[,;\t]", line):
            cell = cell.strip().strip('"')
            if cell.lower().startswith(("http://", "https://", "www.", "youtu")):
                out.append(cell)
    return out


def dedupe(urls: list[str], known: set[str] | None = None) -> tuple[list[UrlInfo], list[UrlInfo], list[UrlInfo]]:
    """Return (accepted, duplicates, invalid)."""
    seen = set(known or ())
    ok: list[UrlInfo] = []
    dups: list[UrlInfo] = []
    bad: list[UrlInfo] = []
    for raw in urls:
        info = classify(raw)
        if not info.valid:
            bad.append(info)
            continue
        key = canonical(info)
        if key in seen:
            dups.append(info)
        else:
            seen.add(key)
            ok.append(info)
    return ok, dups, bad
