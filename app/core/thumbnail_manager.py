"""Pick the best thumbnail from yt-dlp info, download with a size cap, convert WebP to JPEG for embedding."""
from __future__ import annotations

import re
import subprocess
import urllib.request
from urllib.parse import urlparse

from .media_converter import CREATE_NO_WINDOW, find_tool

ALLOWED_HOSTS = ("ytimg.com", "ggpht.com", "googleusercontent.com", "youtube.com")
MAX_BYTES = 10 * 1024 * 1024


def best_thumbnail(info: dict) -> str | None:
    """Highest-resolution thumbnail URL. Prefer JPEG when equal; fall back to the single `thumbnail` field."""
    thumbs = [t for t in (info.get("thumbnails") or []) if t.get("url")]
    if thumbs:
        def score(t):
            area = (t.get("width") or 0) * (t.get("height") or 0)
            pref = t.get("preference") or 0
            jpg = 1 if re.search(r"\.jpe?g(\?|$)", t["url"]) else 0
            return (area, pref, jpg)
        return max(thumbs, key=score)["url"]
    return info.get("thumbnail")


def is_allowed_thumbnail_url(url: str) -> bool:
    p = urlparse(url)
    host = (p.hostname or "").lower()
    return p.scheme == "https" and any(host == h or host.endswith("." + h) for h in ALLOWED_HOSTS)


def download_thumbnail(url: str, dest: str, timeout: int = 15) -> str:
    if not is_allowed_thumbnail_url(url):
        raise ValueError("thumbnail host not allowed")
    req = urllib.request.Request(url, headers={"User-Agent": "YouTubeVideoDownloaderPro"})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - https + host allow-list above
        data = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("thumbnail too large")
    with open(dest, "wb") as fh:
        fh.write(data)
    return dest


def to_jpeg(src: str, dst: str, ffmpeg_dir: str | None = None) -> str:
    ff = find_tool("ffmpeg", ffmpeg_dir)
    if not ff:
        raise RuntimeError("ffmpeg not found")
    r = subprocess.run([ff, "-hide_banner", "-nostdin", "-y", "-i", src, "-frames:v", "1", "-q:v", "2", dst],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, creationflags=CREATE_NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "thumbnail conversion failed")
    return dst
