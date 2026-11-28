"""Update checks against approved sources only (GitHub Releases, PyPI JSON for yt-dlp). Never runs downloaded code.

Installing is user-confirmed and checksum-verified. The app update is delivered as a release asset the user
runs; engine updates replace the bundled yt-dlp package folder in the user-data directory (with rollback).
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlparse

APP_RELEASES_API = "https://api.github.com/repos/AKASH991833/YouTube-Video-Downloader/releases/latest"
YTDLP_RELEASES_API = "https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest"
ALLOWED_DOWNLOAD_HOSTS = ("github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")


@dataclass
class UpdateInfo:
    component: str
    current: str
    latest: str
    available: bool
    notes: str = ""
    asset_url: str = ""
    checksum_url: str = ""


def version_tuple(v: str) -> tuple[int, ...]:
    v = v.lstrip("vV")
    parts = []
    for p in v.replace("-", ".").split("."):
        if p.isdigit():
            parts.append(int(p))
        else:
            break
    return tuple(parts)


def is_newer(latest: str, current: str) -> bool:
    return version_tuple(latest) > version_tuple(current)


def allowed_url(url: str) -> bool:
    p = urlparse(url)
    h = (p.hostname or "").lower()
    return p.scheme == "https" and any(h == d or h.endswith("." + d) for d in ALLOWED_DOWNLOAD_HOSTS)


def _get_json(url: str, timeout: int = 15, opener=urllib.request.urlopen) -> dict:
    if not allowed_url(url):
        raise ValueError("update source not allowed")
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "YouTubeVideoDownloaderPro"})
    with opener(req, timeout=timeout) as r:  # noqa: S310 - https + allow-list above
        return json.loads(r.read(2_000_000).decode("utf-8"))


def _api_ok(url: str) -> bool:
    return urlparse(url).hostname == "api.github.com"


def check_component(component: str, current: str, api_url: str, fetch=None) -> UpdateInfo:
    fetch = fetch or (lambda u: _fetch_api(u))
    data = fetch(api_url)
    latest = data.get("tag_name", "")
    asset = ""
    checksum = ""
    for a in data.get("assets", []):
        n = a.get("name", "")
        if n.endswith("SHA256SUMS.txt"):
            checksum = a.get("browser_download_url", "")
        elif n.endswith((".exe", ".zip")) and not asset:
            asset = a.get("browser_download_url", "")
    return UpdateInfo(component, current, latest, bool(latest) and is_newer(latest, current),
                      (data.get("body") or "")[:4000], asset, checksum)


def _fetch_api(url: str) -> dict:
    if not _api_ok(url):
        raise ValueError("update source not allowed")
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "YouTubeVideoDownloaderPro"})
    with urllib.request.urlopen(req, timeout=15) as r:  # noqa: S310
        return json.loads(r.read(2_000_000).decode("utf-8"))


def verify_download(path: str, sums_text: str, filename: str) -> bool:
    """SHA256SUMS.txt lines look like '<hex>  <name>'."""
    want = None
    for line in sums_text.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[-1].lstrip("*") == filename:
            want = parts[0].lower()
    if not want:
        return False
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest() == want


def download_verified(url: str, sums_url: str, dest_dir: str, fetch_bytes=None) -> str:
    """Download an approved asset, verify against SHA256SUMS.txt, and only then move it into place."""
    if not (allowed_url(url) and allowed_url(sums_url)):
        raise ValueError("download host not allowed")
    os.makedirs(dest_dir, exist_ok=True)
    name = os.path.basename(urlparse(url).path)
    if not name or "/" in name or "\\" in name or name.startswith("."):
        raise ValueError("bad asset name")

    def get(u: str, limit: int) -> bytes:
        if fetch_bytes:
            return fetch_bytes(u)
        req = urllib.request.Request(u, headers={"User-Agent": "YouTubeVideoDownloaderPro"})
        with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310
            return r.read(limit)

    sums = get(sums_url, 1_000_000).decode("utf-8", "replace")
    tmp = os.path.join(dest_dir, name + ".download")
    with open(tmp, "wb") as fh:
        fh.write(get(url, 1_500_000_000))
    if not verify_download(tmp, sums, name):
        os.remove(tmp)
        raise ValueError("checksum verification failed; the file was discarded")
    final = os.path.join(dest_dir, name)
    os.replace(tmp, final)
    return final


def install_engine_with_rollback(new_dir: str, live_dir: str, validate) -> bool:
    """Swap in a new engine folder; restore the old one if `validate()` fails."""
    backup = live_dir + ".bak"
    if os.path.exists(backup):
        shutil.rmtree(backup)
    if os.path.exists(live_dir):
        os.replace(live_dir, backup)
    try:
        shutil.copytree(new_dir, live_dir)
        if not validate():
            raise RuntimeError("validation failed")
        return True
    except Exception:  # noqa: BLE001
        if os.path.exists(live_dir):
            shutil.rmtree(live_dir)
        if os.path.exists(backup):
            os.replace(backup, live_dir)
        return False
