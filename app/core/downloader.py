"""Runs one download with yt-dlp, reports progress, supports pause/cancel via a control object."""
from __future__ import annotations

import os
import threading
from collections.abc import Callable
from dataclasses import dataclass, field

from .extractor import Cancelled, map_error
from .format_selector import DownloadSpec, build_ytdlp_options


class Paused(Exception):
    pass


@dataclass
class Control:
    """Shared flag set by the UI thread. `mode` is 'pause' or 'cancel' once requested."""
    _event: threading.Event = field(default_factory=threading.Event)
    mode: str = ""

    def pause(self):
        self.mode = "pause"
        self._event.set()

    def cancel(self):
        self.mode = "cancel"
        self._event.set()

    @property
    def requested(self) -> bool:
        return self._event.is_set()


@dataclass
class Result:
    ok: bool
    path: str | None = None
    status: str = "completed"  # completed | paused | cancelled | failed
    error: str = ""
    error_code: str = ""
    retryable: bool = False


ProgressCb = Callable[[dict], None]


def run_download(url: str, spec: DownloadSpec, outtmpl: str, control: Control, on_progress: ProgressCb,
                 ffmpeg_dir: str | None = None, speed_limit: int | None = None, fragments: int = 4,
                 retries: int = 5, archive: str | None = None, ydl_factory=None) -> Result:
    """Blocking. Call from a worker thread."""
    final_path: dict[str, str | None] = {"p": None}

    def hook(d: dict):
        if control.requested:
            raise Cancelled() if control.mode == "cancel" else Paused()
        st = d.get("status")
        if st == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            done = d.get("downloaded_bytes") or 0
            on_progress({"state": "downloading", "downloaded": done, "total": total,
                         "progress": (done / total * 100.0) if total else 0.0,
                         "speed": d.get("speed"), "eta": d.get("eta")})
        elif st == "finished":
            on_progress({"state": "merging", "downloaded": d.get("downloaded_bytes") or 0,
                         "total": d.get("total_bytes"), "progress": 100.0})

    def pp_hook(d: dict):
        if control.requested:
            raise Cancelled() if control.mode == "cancel" else Paused()
        if d.get("status") == "started":
            pp = (d.get("postprocessor") or "").lower()
            state = "converting" if "extractaudio" in pp or "convertor" in pp else (
                "embedding" if "embed" in pp or "metadata" in pp or "thumbnail" in pp else "merging")
            on_progress({"state": state})
        if d.get("status") == "finished":
            fp = (d.get("info_dict") or {}).get("filepath")
            if fp:
                final_path["p"] = fp

    opts = build_ytdlp_options(spec, outtmpl, ffmpeg_dir, speed_limit, fragments, retries, archive)
    opts["progress_hooks"] = [hook]
    opts["postprocessor_hooks"] = [pp_hook]
    try:
        if ydl_factory is None:
            import yt_dlp
            ydl_factory = yt_dlp.YoutubeDL
        with ydl_factory(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if info and not final_path["p"]:
                reqs = info.get("requested_downloads") or []
                if reqs and reqs[0].get("filepath"):
                    final_path["p"] = reqs[0]["filepath"]
                else:
                    try:
                        final_path["p"] = ydl.prepare_filename(info)
                    except Exception:  # noqa: BLE001
                        pass
        p = final_path["p"]
        if p and not os.path.exists(p):
            base = os.path.splitext(p)[0]
            for ext in (".mp4", ".mkv", ".webm", ".mp3", ".m4a", ".opus", ".flac", ".wav", ".mov", ".ogg", ".aac"):
                if os.path.exists(base + ext):
                    p = base + ext
                    break
        return Result(True, p)
    except Paused:
        return Result(False, status="paused")
    except Cancelled:
        return Result(False, status="cancelled")
    except Exception as e:  # noqa: BLE001
        # yt-dlp wraps hook exceptions in DownloadError; look through to the cause
        cause = e
        seen = 0
        while cause is not None and seen < 5:
            if isinstance(cause, Cancelled):
                return Result(False, status="cancelled")
            if isinstance(cause, Paused):
                return Result(False, status="paused")
            cause = cause.__cause__ or cause.__context__
            seen += 1
        if control.requested:
            return Result(False, status="paused" if control.mode == "pause" else "cancelled")
        fe = map_error(e)
        return Result(False, status="failed", error=fe.message, error_code=fe.code, retryable=fe.retryable)


def remove_partials(dest_dir: str, stem: str) -> int:
    """Delete .part/.ytdl leftovers for a cancelled task. Only touches files starting with the task's stem."""
    if not stem:
        return 0
    n = 0
    try:
        for f in os.listdir(dest_dir):
            if f.startswith(stem) and (f.endswith((".part", ".ytdl", ".temp")) or ".part-" in f):
                try:
                    os.remove(os.path.join(dest_dir, f))
                    n += 1
                except OSError:
                    pass
    except OSError:
        pass
    return n
