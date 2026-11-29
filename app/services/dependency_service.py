"""Detect and verify bundled tools (yt-dlp, ffmpeg, ffprobe, deno). Offer repair guidance."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

from ..core.media_converter import CREATE_NO_WINDOW, find_tool
from ..utils import paths

MIN_VERSIONS = {"ffmpeg": (5, 0), "yt-dlp": (2024, 1)}


@dataclass
class ToolStatus:
    name: str
    found: bool
    path: str = ""
    version: str = ""
    ok: bool = False
    detail: str = ""


def _run_version(cmd: list[str]) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15, creationflags=CREATE_NO_WINDOW)
        return (r.stdout or r.stderr).splitlines()[0] if (r.stdout or r.stderr) else ""
    except Exception:  # noqa: BLE001
        return ""


def _parse_ver(text: str) -> tuple[int, ...]:
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text)
    return tuple(int(x) for x in m.groups() if x) if m else ()


def check_ffmpeg(name: str = "ffmpeg", ffmpeg_dir: str | None = None) -> ToolStatus:
    p = find_tool(name, ffmpeg_dir or str(paths.bin_dir()))
    if not p:
        return ToolStatus(name, False, detail=f"{name} was not found. Use Repair or reinstall the app.")
    v = _run_version([p, "-version"])
    ver = _parse_ver(v)
    ok = bool(ver) and (name != "ffmpeg" or ver >= MIN_VERSIONS["ffmpeg"] or "git" in v or "N-" in v)
    return ToolStatus(name, True, p, v.split(" ")[2] if v.count(" ") > 2 else v, ok,
                      "" if ok else "Version could not be verified or is too old.")


def check_ytdlp() -> ToolStatus:
    try:
        import yt_dlp
        from yt_dlp.version import __version__
        ver = _parse_ver(__version__)
        return ToolStatus("yt-dlp", True, os.path.dirname(yt_dlp.__file__), __version__, bool(ver), "")
    except Exception as e:  # noqa: BLE001
        return ToolStatus("yt-dlp", False, detail=f"yt-dlp import failed: {e}")


def check_deno() -> ToolStatus:
    import shutil
    for cand in (str(paths.bin_dir() / ("deno.exe" if os.name == "nt" else "deno")), shutil.which("deno") or ""):
        if cand and os.path.isfile(cand):
            v = _run_version([cand, "--version"])
            return ToolStatus("deno", True, cand, v.replace("deno ", ""), bool(v), "")
    return ToolStatus("deno", False, detail="JavaScript runtime not found. Some YouTube formats may be missing. Use Repair.")


def check_all(ffmpeg_dir: str | None = None) -> list[ToolStatus]:
    return [check_ytdlp(), check_ffmpeg("ffmpeg", ffmpeg_dir), check_ffmpeg("ffprobe", ffmpeg_dir), check_deno()]


def sha256_file(path: str | Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def verify_manifest(manifest_path: str | Path, root: str | Path | None = None) -> list[tuple[str, bool, str]]:
    """Compare files in dependencies/ against dependencies/manifest.json ({"files": {"relpath": "sha256"}})."""
    root = Path(root or paths.bin_dir())
    try:
        manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [("manifest", False, f"cannot read manifest: {e}")]
    out = []
    for rel, want in (manifest.get("files") or {}).items():
        f = root / rel
        if not f.is_file():
            out.append((rel, False, "missing"))
        else:
            got = sha256_file(f)
            out.append((rel, got == want.lower(), "ok" if got == want.lower() else "checksum mismatch"))
    return out


def diagnostics_report(settings: dict, tool_status: list[ToolStatus], free_bytes: int | None, app_version: str) -> dict:
    """Privacy-safe: no URLs, titles, paths under the user's home, cookies or settings values that hold paths."""
    import platform
    safe_settings = {k: v for k, v in settings.items() if k not in ("download_dir", "audio_dir", "video_dir", "window_geometry")}
    return {
        "app_version": app_version, "python": platform.python_version(), "os": platform.platform(),
        "tools": [asdict(t) | {"path": "<redacted>"} for t in tool_status],
        "free_bytes_in_download_dir": free_bytes, "settings": safe_settings,
    }
