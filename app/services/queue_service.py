"""Persistent download queue: worker threads, concurrency, retry with backoff, pause/resume/cancel."""
from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Callable
from datetime import datetime

from ..core import downloader as dl
from ..core.format_selector import DownloadSpec
from ..database.connection import Database
from ..database.repositories import History, Settings, Tasks, log_error


def _now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class QueueService:
    def __init__(self, db: Database, runner: Callable[..., dl.Result] = dl.run_download,
                 ffmpeg_dir: str | None = None, on_change: Callable[[int], None] | None = None,
                 backoff_base: float = 2.0, verify: Callable[[str], tuple[bool, str]] | None = None):
        self.db = db
        self.tasks = Tasks(db)
        self.history = History(db)
        self.settings = Settings(db)
        self.runner = runner
        self.ffmpeg_dir = ffmpeg_dir
        self.on_change = on_change or (lambda tid: None)
        self.backoff_base = backoff_base
        self.verify = verify
        self._controls: dict[int, dl.Control] = {}
        self._threads: dict[int, threading.Thread] = {}
        self._lock = threading.RLock()
        self._running = False
        self._paused_all = False
        self._sched: threading.Thread | None = None
        self._wake = threading.Event()
        self._speeds: dict[int, float] = {}

    # --- lifecycle ---
    def start(self):
        with self._lock:
            if self._running:
                return
            self._running = True
        self._sched = threading.Thread(target=self._loop, name="queue-scheduler", daemon=True)
        self._sched.start()

    def stop(self, wait: float = 5.0):
        with self._lock:
            self._running = False
            for c in self._controls.values():
                c.pause()  # leaves partial files so a restart resumes
        self._wake.set()
        for t in list(self._threads.values()):
            if t.ident is not None:
                t.join(timeout=wait)
        if self._sched and self._sched.ident is not None:
            self._sched.join(timeout=wait)

    def kick(self):
        self._wake.set()

    # --- user actions ---
    def pause(self, task_id: int):
        with self._lock:
            c = self._controls.get(task_id)
        if c:
            c.pause()
        else:
            t = self.tasks.get(task_id)
            if t and t["status"] in ("queued", "waiting"):
                self.tasks.update(task_id, status="paused")
                self.on_change(task_id)

    def resume(self, task_id: int):
        t = self.tasks.get(task_id)
        if t and t["status"] in ("paused", "failed", "cancelled"):
            self.tasks.update(task_id, status="queued", error=None)
            self.on_change(task_id)
            self.kick()

    def cancel(self, task_id: int):
        with self._lock:
            c = self._controls.get(task_id)
        if c:
            c.cancel()
        else:
            t = self.tasks.get(task_id)
            if t and t["status"] not in ("completed", "cancelled"):
                self.tasks.update(task_id, status="cancelled")
                self.on_change(task_id)

    def retry(self, task_id: int):
        t = self.tasks.get(task_id)
        if t and t["status"] in ("failed", "cancelled"):
            self.tasks.update(task_id, status="queued", error=None, attempts=0, progress=0)
            self.on_change(task_id)
            self.kick()

    def pause_all(self):
        self._paused_all = True
        for t in self.tasks.list(("downloading", "analyzing", "merging")):
            self.pause(t["id"])
        for t in self.tasks.list(("queued", "waiting")):
            self.tasks.update(t["id"], status="paused")

    def resume_all(self):
        self._paused_all = False
        for t in self.tasks.list(("paused",)):
            self.tasks.update(t["id"], status="queued")
        self.kick()

    def retry_failed(self) -> int:
        n = 0
        for t in self.tasks.list(("failed",)):
            self.retry(t["id"])
            n += 1
        return n

    def total_speed(self) -> float:
        return sum(self._speeds.values())

    def active_count(self) -> int:
        with self._lock:
            return len(self._threads)

    # --- engine ---
    def _loop(self):
        while self._running:
            try:
                self._fill_slots()
            except Exception as e:  # noqa: BLE001
                log_error(self.db, "queue", repr(e))
            self._wake.wait(timeout=1.0)
            self._wake.clear()

    def _fill_slots(self):
        if self._paused_all:
            return
        limit = max(1, self.settings.get_int("max_concurrent"))
        while True:
            with self._lock:
                if len(self._threads) >= limit or not self._running:
                    return
            t = self.tasks.next_runnable(_now_iso())
            if not t:
                return
            self.tasks.update(t["id"], status="downloading", error=None)
            ctl = dl.Control()
            th = threading.Thread(target=self._work, args=(t["id"], ctl), name=f"dl-{t['id']}", daemon=True)
            with self._lock:
                self._controls[t["id"]] = ctl
                self._threads[t["id"]] = th
            th.start()
            self.on_change(t["id"])

    def _work(self, task_id: int, ctl: dl.Control):
        try:
            self._run_task(task_id, ctl)
        except Exception as e:  # noqa: BLE001
            log_error(self.db, "task", repr(e))
            self.tasks.update(task_id, status="failed", error=f"Internal error: {e}")
        finally:
            with self._lock:
                self._controls.pop(task_id, None)
                self._threads.pop(task_id, None)
            self._speeds.pop(task_id, None)
            self.on_change(task_id)
            self._wake.set()

    def _run_task(self, task_id: int, ctl: dl.Control):
        t = self.tasks.get(task_id)
        spec = DownloadSpec(**{k: v for k, v in json.loads(t["spec_json"]).items() if k in DownloadSpec.__dataclass_fields__})
        os.makedirs(t["dest_dir"], exist_ok=True)
        stem = t["filename"] or "%(title)s"
        outtmpl = os.path.join(t["dest_dir"].replace("%", "%%"), stem + ".%(ext)s")
        last = {"t": 0.0}

        def on_progress(p: dict):
            st = p.get("state")
            fields = {}
            if st == "downloading":
                now = time.time()
                if now - last["t"] < 0.4:
                    self._speeds[task_id] = p.get("speed") or 0.0
                    return
                last["t"] = now
                fields = dict(progress=p.get("progress", 0.0), downloaded_bytes=p.get("downloaded", 0),
                              total_bytes=p.get("total"), speed=p.get("speed"), eta=p.get("eta"), status="downloading")
                self._speeds[task_id] = p.get("speed") or 0.0
            elif st in ("merging", "converting", "embedding"):
                fields = dict(status=st, speed=None, eta=None)
                self._speeds.pop(task_id, None)
            if fields:
                self.tasks.update(task_id, **fields)
                self.on_change(task_id)

        res = self.runner(t["url"], spec, outtmpl, ctl, on_progress, ffmpeg_dir=self.ffmpeg_dir,
                          speed_limit=(self.settings.get_int("speed_limit_kbps") * 1024) or None,
                          fragments=max(1, self.settings.get_int("fragments")),
                          retries=self.settings.get_int("retry_limit"))
        if res.status == "completed":
            path = res.path or ""
            if self.verify and path:
                ok, why = self.verify(path)
                if not ok:
                    self.tasks.update(task_id, status="failed", error=f"Integrity check failed: {why}")
                    return
            size = os.path.getsize(path) if path and os.path.exists(path) else None
            self.tasks.update(task_id, status="completed", progress=100.0, output_path=path, speed=None, eta=None,
                              downloaded_bytes=size or t["downloaded_bytes"], total_bytes=size or t["total_bytes"])
            dur = None
            try:
                from ..core import media_converter as _mc
                if path and os.path.exists(path):
                    dur = int(round(_mc.probe(path).get("duration") or 0)) or None
            except Exception:  # noqa: BLE001 - duration is optional metadata
                dur = None
            self.history.add(duration=dur, task_id=task_id, video_id=t["video_id"], url=t["url"], title=t["title"], channel=t["channel"],
                             kind=spec.kind, format=spec.container if spec.kind == "video" else spec.audio_format,
                             quality=(f"{spec.height}p" if spec.height else "best") if spec.kind == "video" else spec.bitrate,
                             size_bytes=size, file_path=path, thumbnail=t["thumbnail"], playlist_id=t["playlist_id"],
                             playlist_title=t["playlist_title"])
        elif res.status == "paused":
            self.tasks.update(task_id, status="paused", speed=None, eta=None)
        elif res.status == "cancelled":
            dl.remove_partials(t["dest_dir"], (t["filename"] or ""))
            self.tasks.update(task_id, status="cancelled", speed=None, eta=None)
        else:
            attempts = (t["attempts"] or 0) + 1
            if res.retryable and attempts <= self.settings.get_int("retry_limit") and self._running:
                self.tasks.update(task_id, status="queued", attempts=attempts, error=res.error)
                self.on_change(task_id)
                time.sleep(min(self.backoff_base ** attempts, 60))
            else:
                self.tasks.update(task_id, status="failed", attempts=attempts, error=res.error or "failed")
                log_error(self.db, "download", f"{res.error_code}: {res.error}")
