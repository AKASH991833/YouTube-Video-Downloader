"""Thin wrapper over yt-dlp for metadata extraction, with caching, timeout and error mapping."""
from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

CACHE_TTL = 15 * 60


@dataclass
class FriendlyError:
    code: str
    message: str
    retryable: bool


_RULES = [
    ("private video", "private", "This video is private. Only its owner can access it.", False),
    ("video unavailable", "unavailable", "This video is unavailable. It may have been deleted.", False),
    ("this video has been removed", "deleted", "This video was removed.", False),
    ("members-only", "members", "This video is for channel members only. This app does not bypass access limits.", False),
    ("sign in to confirm your age", "age", "This video is age-restricted and needs a signed-in account. This app does not use your browser login.", False),
    ("sign in to confirm you", "bot", "YouTube asked for a sign-in check. Try again later or update the engine.", True),
    ("drm", "drm", "This video is DRM protected. It cannot be downloaded.", False),
    ("not available in your country", "geo", "This video is not available in your country.", False),
    ("unsupported url", "unsupported", "This link is not supported.", False),
    ("requested format is not available", "format", "That quality is not available for this video.", False),
    ("http error 429", "ratelimit", "Too many requests. Wait a few minutes and retry.", True),
    ("unable to download webpage", "network", "Could not reach the site. Check your internet connection.", True),
    ("getaddrinfo failed", "dns", "DNS lookup failed. Check your internet connection.", True),
    ("name or service not known", "dns", "DNS lookup failed. Check your internet connection.", True),
    ("temporary failure in name resolution", "dns", "DNS lookup failed. Check your internet connection.", True),
    ("timed out", "timeout", "The connection timed out.", True),
    ("connection reset", "network", "The connection was interrupted.", True),
    ("urlopen error", "network", "Could not reach the site. Check your internet connection.", True),
    ("no space left", "disk", "The disk is full.", False),
    ("permission denied", "permission", "No permission to write to that folder.", False),
    ("ffmpeg", "ffmpeg", "Media processing (FFmpeg) failed. Run Diagnostics and use Repair.", False),
    ("nsig", "engine_outdated", "The download engine looks outdated. Update it in Application Updates.", True),
    ("unable to extract", "engine_outdated", "The download engine could not read this page. Update the engine and retry.", True),
]


def map_error(exc: BaseException | str) -> FriendlyError:
    text = str(exc)
    low = text.lower()
    for needle, code, msg, retry in _RULES:
        if needle in low:
            return FriendlyError(code, msg, retry)
    return FriendlyError("unknown", "Something went wrong: " + text.splitlines()[0][:200], True)


class Cancelled(Exception):
    pass


class Extractor:
    def __init__(self, ydl_factory: Callable[[dict], object] | None = None, ffmpeg_dir: str | None = None):
        self._factory = ydl_factory or self._default_factory
        self._cache: dict[tuple, tuple[float, dict]] = {}
        self._lock = threading.Lock()
        self.ffmpeg_dir = ffmpeg_dir

    @staticmethod
    def _default_factory(opts: dict):
        import yt_dlp
        return yt_dlp.YoutubeDL(opts)

    def _opts(self, flat: bool, timeout: int) -> dict:
        o = {"quiet": True, "no_warnings": True, "skip_download": True, "socket_timeout": timeout,
             "noplaylist": not flat, "extract_flat": "in_playlist" if flat else False,
             "ignoreerrors": False, "cookiefile": None}
        if flat:
            o["lazy_playlist"] = True
        return o

    def extract(self, url: str, flat: bool = False, timeout: int = 20, retries: int = 2,
                cancel: threading.Event | None = None, use_cache: bool = True) -> dict:
        key = (url, flat)
        now = time.time()
        if use_cache:
            with self._lock:
                hit = self._cache.get(key)
                if hit and now - hit[0] < CACHE_TTL:
                    return hit[1]
        last: BaseException | None = None
        for attempt in range(retries + 1):
            if cancel and cancel.is_set():
                raise Cancelled()
            try:
                with self._factory(self._opts(flat, timeout)) as ydl:
                    info = ydl.extract_info(url, download=False)
                info = ydl.sanitize_info(info) if hasattr(ydl, "sanitize_info") else info
                with self._lock:
                    self._cache[key] = (time.time(), info)
                return info
            except Exception as e:  # noqa: BLE001 - mapped below
                last = e
                fe = map_error(e)
                if not fe.retryable or attempt == retries:
                    break
                time.sleep(min(2 ** attempt, 5))
        assert last is not None
        raise ExtractionError(map_error(last), str(last)) from last

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()


class ExtractionError(Exception):
    def __init__(self, friendly: FriendlyError, raw: str = ""):
        super().__init__(friendly.message)
        self.friendly = friendly
        self.raw = raw
