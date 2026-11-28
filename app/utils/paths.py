"""Where things live. Portable mode keeps everything beside the exe (marker file `portable.flag`)."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parents[2]


def exe_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return app_root()


def is_portable() -> bool:
    return (exe_dir() / "portable.flag").exists()


def data_dir() -> Path:
    if is_portable():
        p = exe_dir() / "data"
    elif os.name == "nt":
        p = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "YouTubeVideoDownloaderPro"
    elif sys.platform == "darwin":
        p = Path.home() / "Library" / "Application Support" / "YouTubeVideoDownloaderPro"
    else:
        p = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / "YouTubeVideoDownloaderPro"
    p.mkdir(parents=True, exist_ok=True)
    return p


def temp_dir() -> Path:
    p = data_dir() / "tmp"
    p.mkdir(parents=True, exist_ok=True)
    return p


def log_dir() -> Path:
    p = data_dir() / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def bin_dir() -> Path:
    """Bundled tools (ffmpeg, ffprobe, deno). Under the install folder, read-only."""
    return app_root() / "dependencies"


def default_download_dir() -> Path:
    p = Path.home() / "Downloads" / "YouTube Video Downloader Pro"
    return p
