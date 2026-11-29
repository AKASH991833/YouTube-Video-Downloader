"""Tag metadata and cover art. MP3 uses ID3v2.3 (APIC) so VLC and Windows apps show artwork."""
from __future__ import annotations

import os
import shutil
import subprocess

from .media_converter import CREATE_NO_WINDOW, find_tool


def info_to_tags(info: dict, playlist_title: str = "", track: int | None = None) -> dict:
    d = info.get("upload_date") or ""
    year = d[:4] if len(d) >= 4 else ""
    return {
        "title": info.get("track") or info.get("title") or "",
        "artist": info.get("artist") or info.get("creator") or info.get("channel") or info.get("uploader") or "",
        "album": info.get("album") or playlist_title or info.get("channel") or "",
        "date": year,
        "comment": info.get("webpage_url") or "",
        "description": (info.get("description") or "")[:1000],
        "genre": info.get("genre") or "",
        "track": str(track) if track else "",
        "channel": info.get("channel") or "",
    }


def write_tags_ffmpeg(path: str, tags: dict, cover: str | None = None, ffmpeg_dir: str | None = None) -> str:
    """Rewrite tags (and optionally cover) via stream copy into a temp file, then swap it in."""
    ff = find_tool("ffmpeg", ffmpeg_dir)
    if not ff:
        raise RuntimeError("ffmpeg not found")
    ext = os.path.splitext(path)[1].lower()
    tmp = path + ".tagtmp" + ext
    cmd = [ff, "-hide_banner", "-nostdin", "-y", "-i", path]
    if cover:
        cmd += ["-i", cover]
    cmd += ["-map", "0:a?", "-map", "0:v?"] if not cover else ["-map", "0:a", "-map", "1:v"]
    cmd += ["-c", "copy"]
    if cover:
        cmd += ["-disposition:v", "attached_pic"]
        if ext == ".mp3":
            cmd += ["-id3v2_version", "3", "-metadata:s:v", "title=Album cover", "-metadata:s:v", "comment=Cover (front)"]
    for k, v in tags.items():
        if v:
            cmd += ["-metadata", f"{k}={v}"]
    cmd += [tmp]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, creationflags=CREATE_NO_WINDOW)
    if r.returncode != 0:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise RuntimeError(r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "tagging failed")
    shutil.move(tmp, path)
    return path


def read_tags(path: str) -> dict:
    from mutagen import File
    f = File(path, easy=True)
    return dict(f.tags or {}) if f else {}


def has_cover(path: str, ffmpeg_dir: str | None = None) -> bool:
    from .media_converter import probe
    return probe(path, ffmpeg_dir)["has_cover"]
