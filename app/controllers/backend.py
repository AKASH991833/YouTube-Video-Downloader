"""QML-facing controller. All blocking work runs in threads; results come back as signals."""
from __future__ import annotations

import json
import os
import threading
from dataclasses import asdict

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication

from .. import __version__
from ..core import duplicate_detector as dd
from ..core import filename_manager as fm
from ..core import format_selector as fs
from ..core import media_converter as mc
from ..core import storage_manager as sm
from ..core import url_tools as ut
from ..core.extractor import ExtractionError, Extractor
from ..core.playlist_manager import Selection, entries_from_info, parse_range_spec
from ..database.connection import Database
from ..database.repositories import History, Playlists, Presets, Settings, Tasks, log_error
from ..models.list_models import DictListModel
from ..services import dependency_service as deps
from ..services import update_service as upd
from ..services.clipboard_service import ClipboardWatcher
from ..services.queue_service import QueueService
from ..services.recovery_service import recover
from ..services.scheduler_service import parse_when
from ..utils import i18n, paths

TASK_ROLES = ["id", "title", "channel", "thumbnail", "status", "progress", "speed", "eta", "total", "done", "error",
               "dest", "output", "format", "quality", "priority"]
PL_ROLES = ["index", "video_id", "title", "channel", "duration", "available", "note", "downloaded", "selected", "thumbnail", "dur_text"]
HIST_ROLES = ["id", "title", "channel", "kind", "format", "quality", "size", "path", "url", "date", "thumbnail", "exists"]


def _fmt_dur(s):
    if s is None:
        return ""
    s = int(s)
    h, r = divmod(s, 3600)
    m, sec = divmod(r, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def _task_row(t) -> dict:
    spec = json.loads(t["spec_json"] or "{}")
    return {
        "id": t["id"], "title": t["title"] or t["url"], "channel": t["channel"] or "", "thumbnail": t["thumbnail"] or "",
        "status": t["status"], "progress": float(t["progress"] or 0), "speed": t["speed"] or 0, "eta": t["eta"] or -1,
        "total": t["total_bytes"] or 0, "done": t["downloaded_bytes"] or 0, "error": t["error"] or "",
        "dest": t["dest_dir"], "output": t["output_path"] or "",
        "format": spec.get("container") if spec.get("kind") == "video" else spec.get("audio_format", ""),
        "quality": (f"{spec['height']}p" if spec.get("height") else "Best") if spec.get("kind") == "video" else spec.get("bitrate", "best"),
        "priority": t["priority"],
    }


class Backend(QObject):
    analyzed = Signal(str)
    analyzeFailed = Signal(str)
    toast = Signal(str, str)  # kind, message
    tasksChanged = Signal()
    statsChanged = Signal()
    settingsChanged = Signal()
    playlistChanged = Signal()
    converterDone = Signal(str)
    diagnosticsReady = Signal(str)
    updatesReady = Signal(str)
    clipboardUrl = Signal(str)
    allDone = Signal()
    languageChanged = Signal()
    namesPreview = Signal(str)

    def __init__(self, db_path: str | None = None, runner=None, parent=None):
        super().__init__(parent)
        self.db = Database(db_path or str(paths.data_dir() / "app.db"))
        self.settings = Settings(self.db)
        self.tasks = Tasks(self.db)
        self.history = History(self.db)
        self.presets = Presets(self.db)
        self.playlists = Playlists(self.db)
        self.extractor = Extractor()
        self._ffmpeg_dir = str(paths.bin_dir())
        kw = {"runner": runner} if runner else {}
        self.queue = QueueService(self.db, ffmpeg_dir=self._ffmpeg_dir, on_change=self._on_task_change,
                                  verify=lambda p: mc.verify_media(p, self._ffmpeg_dir), **kw)
        self.tr = i18n.Translator(self.settings.get("language"))
        self.clip = ClipboardWatcher(self.settings.get_bool("clipboard_monitor"))
        self._active_model = DictListModel(TASK_ROLES)
        self._queue_model = DictListModel(TASK_ROLES)
        self._completed_model = DictListModel(TASK_ROLES)
        self._failed_model = DictListModel(TASK_ROLES)
        self._history_model = DictListModel(HIST_ROLES)
        self._library_model = DictListModel(HIST_ROLES)
        self._playlist_model = DictListModel(PL_ROLES)
        self._selection: Selection | None = None
        self._last_info: dict = {}
        self._pl_meta: dict = {}
        self._cancel_analyze = threading.Event()
        self._refresh_pending = False
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.setInterval(250)
        self._refresh_timer.timeout.connect(self._refresh_tasks)
        self._clip_timer = QTimer(self)
        self._clip_timer.setInterval(1500)
        self._clip_timer.timeout.connect(self._poll_clipboard)
        if self.clip.enabled:
            self._clip_timer.start()
        self._prev_active = 0
        info = recover(self.tasks)
        self.recovered = info["requeued"]
        self._refresh_tasks()
        self.queue.start()


    @Property(QObject, constant=True)
    def active_model(self):
        return self._active_model

    @Property(QObject, constant=True)
    def queue_model(self):
        return self._queue_model

    @Property(QObject, constant=True)
    def completed_model(self):
        return self._completed_model

    @Property(QObject, constant=True)
    def failed_model(self):
        return self._failed_model

    @Property(QObject, constant=True)
    def history_model(self):
        return self._history_model

    @Property(QObject, constant=True)
    def library_model(self):
        return self._library_model

    @Property(QObject, constant=True)
    def playlist_model(self):
        return self._playlist_model

    @Property(int, constant=True)
    def recoveredCount(self):
        return self.recovered

    # ---------- plumbing ----------
    def _on_task_change(self, task_id: int):
        # called from worker threads; hop to the GUI thread via a queued signal-like single-shot
        QTimer.singleShot(0, self._schedule_refresh) if threading.current_thread() is threading.main_thread() else self._invoke_refresh()

    def _invoke_refresh(self):
        from PySide6.QtCore import QMetaObject, Qt
        QMetaObject.invokeMethod(self, "_schedule_refresh", Qt.QueuedConnection)

    @Slot()
    def _schedule_refresh(self):
        if not self._refresh_timer.isActive():
            self._refresh_timer.start()

    def _refresh_tasks(self):
        rows = [_task_row(t) for t in self.tasks.list()]
        live = ("downloading", "analyzing", "merging", "converting", "embedding")
        self._active_model.set_rows([r for r in rows if r["status"] in live])
        self._queue_model.set_rows([r for r in rows if r["status"] in ("queued", "waiting", "paused")])
        self._completed_model.set_rows([r for r in rows if r["status"] == "completed"])
        self._failed_model.set_rows([r for r in rows if r["status"] in ("failed", "cancelled")])
        active = len(self._active_model.rows()) + len(self._queue_model.rows())
        if self._prev_active > 0 and active == 0 and not self.tasks.list(("paused",)):
            self.allDone.emit()
        self._prev_active = active
        self.tasksChanged.emit()
        self.statsChanged.emit()

    @Slot(str, result=str)
    def t(self, key: str) -> str:
        return self.tr.t(key)

    # ---------- settings ----------
    @Slot(str, result=str)
    def getSetting(self, key: str) -> str:
        return self.settings.get(key)

    @Slot(str, str)
    def setSetting(self, key: str, value: str):
        self.settings.set(key, value)
        if key == "language":
            self.tr.set_language(value)
            self.languageChanged.emit()
        if key == "clipboard_monitor":
            self.clip.enabled = value.lower() == "true"
            self._clip_timer.start() if self.clip.enabled else self._clip_timer.stop()
        if key == "max_concurrent":
            self.queue.kick()
        self.settingsChanged.emit()

    @Slot(result=str)
    def allSettings(self) -> str:
        return json.dumps(self.settings.all())

    @Slot()
    def resetSettings(self):
        self.settings.reset()
        self.settingsChanged.emit()

    @Slot(str, result=str)
    def exportSettings(self, path: str) -> str:
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.settings.export_json())
            return ""
        except OSError as e:
            return str(e)

    @Slot(str, result=str)
    def importSettings(self, path: str) -> str:
        try:
            with open(path, encoding="utf-8") as f:
                n = self.settings.import_json(f.read())
            self.settingsChanged.emit()
            return f"Imported {n} settings"
        except (OSError, ValueError) as e:
            return f"Import failed: {e}"

    @Property(str, notify=settingsChanged)
    def downloadDir(self) -> str:
        return self.settings.get("download_dir") or str(paths.default_download_dir())

    @Slot(str)
    def setDownloadDir(self, url_or_path: str):
        p = QUrl(url_or_path).toLocalFile() if url_or_path.startswith("file:") else url_or_path
        self.settings.set("download_dir", p)
        self.settingsChanged.emit()

    @Property(str, constant=True)
    def version(self) -> str:
        return __version__

    # ---------- URL input ----------
    @Slot(str, result=str)
    def classifyInput(self, blob: str) -> str:
        urls = ut.parse_many(blob)
        ok, dups, bad = ut.dedupe(urls)
        hist = self.history.downloaded_ids()
        return json.dumps({
            "valid": [{"url": u.url, "kind": u.kind, "needs_choice": u.needs_choice, "video_id": u.video_id,
                       "playlist_id": u.playlist_id, "previously_downloaded": bool(u.video_id and u.video_id in hist)} for u in ok],
            "duplicates": [u.url for u in dups], "invalid": [{"input": u.original, "error": u.error} for u in bad],
        })

    @Slot(str, result=str)
    def importUrlFile(self, path: str) -> str:
        p = QUrl(path).toLocalFile() if path.startswith("file:") else path
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                if os.path.getsize(p) > 5_000_000:
                    return ""
                return "\n".join(ut.parse_import_file(f.read()))
        except OSError:
            return ""

    @Slot(result=str)
    def clipboardText(self) -> str:
        return QGuiApplication.clipboard().text()

    def _poll_clipboard(self):
        u = self.clip.offer(QGuiApplication.clipboard().text())
        if u:
            self.clipboardUrl.emit(u)

    # ---------- analyze ----------
    @Slot(str, bool)
    def analyze(self, url: str, playlist: bool):
        info = ut.classify(url)
        if not info.valid:
            self.analyzeFailed.emit(json.dumps({"code": "invalid", "message": f"Invalid link: {info.error}", "retryable": False}))
            return
        self._cancel_analyze.clear()
        target = ut.canonical(info, playlist)
        flat = info.kind == ut.KIND_PLAYLIST or (playlist and bool(info.playlist_id)) or info.kind == ut.KIND_CHANNEL

        def work():
            try:
                data = self.extractor.extract(target, flat=flat, cancel=self._cancel_analyze)
                self._last_info = data
                if flat:
                    self._load_playlist(data, target)
                    out = {"type": "playlist", "title": data.get("title"), "channel": data.get("channel") or data.get("uploader"),
                           "count": len(data.get("entries") or []), "id": data.get("id")}
                else:
                    opts = fs.analyze_formats(data)
                    out = {"type": "video", "id": data.get("id"), "title": data.get("title"), "channel": data.get("channel") or data.get("uploader"),
                           "duration": data.get("duration"), "dur_text": _fmt_dur(data.get("duration")), "upload_date": data.get("upload_date"),
                           "thumbnail": __import__("app.core.thumbnail_manager", fromlist=["x"]).best_thumbnail(data),
                           "qualities": [asdict(q) for q in opts.qualities], "audio": opts.audio[:12],
                           "subtitles": opts.subtitles, "auto_subtitles": opts.auto_subtitles[:40], "audio_langs": opts.audio_langs,
                           "hdr": opts.has_hdr, "availability": data.get("availability") or "public",
                           "playlist_title": data.get("playlist_title") or "", "url": target}
                    top_abr = max((a["abr"] or 0 for a in opts.audio), default=0)
                    out["source_abr"] = top_abr
                self.analyzed.emit(json.dumps(out, default=str))
            except ExtractionError as e:
                self.analyzeFailed.emit(json.dumps({"code": e.friendly.code, "message": e.friendly.message, "retryable": e.friendly.retryable}))
            except Exception as e:  # noqa: BLE001
                log_error(self.db, "analyze", repr(e))
                self.analyzeFailed.emit(json.dumps({"code": "unknown", "message": "Analysis failed: " + str(e)[:150], "retryable": True}))

        threading.Thread(target=work, daemon=True, name="analyze").start()

    @Slot()
    def cancelAnalyze(self):
        self._cancel_analyze.set()

    # ---------- playlist ----------
    def _load_playlist(self, data: dict, url: str):
        entries = entries_from_info(data, self.history.downloaded_ids())
        self._selection = Selection(entries)
        self._pl_meta = {"id": data.get("id") or "", "title": data.get("title") or "Playlist", "url": url}
        ids = [e.video_id for e in entries if e.video_id]
        fresh = self.playlists.new_since_last_sync(self._pl_meta["id"], ids)
        self._pl_meta["new_since_sync"] = len(fresh)
        self._refresh_playlist()

    def _refresh_playlist(self, **flt):
        if not self._selection:
            self._playlist_model.set_rows([])
            return
        rows = []
        for e in self._selection.filtered(**flt):
            rows.append({"index": e.index, "video_id": e.video_id, "title": e.title, "channel": e.channel, "duration": e.duration or 0,
                         "available": e.available, "note": e.status_note, "downloaded": e.downloaded, "selected": e.selected,
                         "thumbnail": e.thumbnail, "dur_text": _fmt_dur(e.duration)})
        self._playlist_model.set_rows(rows)
        self.playlistChanged.emit()

    @Slot(str, result=str)
    def playlistAction(self, spec: str) -> str:
        """spec is JSON: {"op": "all|none|invert|range|first|last|odd|even|available|new|toggle|filter", ...}"""
        s = json.loads(spec)
        if not self._selection:
            return "" if s.get("op") == "filter" else "No playlist loaded"
        op = s.get("op")
        sel = self._selection
        try:
            if op == "all":
                sel.select_all()
            elif op == "none":
                sel.deselect_all()
            elif op == "invert":
                sel.invert()
            elif op == "range":
                idx = parse_range_spec(str(s.get("value", "")), max((e.index for e in sel.entries), default=0))
                sel.select_indexes(idx)
            elif op == "first":
                sel.select_first(int(s["value"]))
            elif op == "last":
                sel.select_last(int(s["value"]))
            elif op == "odd":
                sel.select_odd()
            elif op == "even":
                sel.select_even()
            elif op == "available":
                sel.select_available()
            elif op == "new":
                sel.select_not_downloaded()
            elif op == "toggle":
                sel.set(int(s["index"]), bool(s["value"]))
        except (ValueError, KeyError):
            return "Could not understand that selection"
        flt = s.get("filter") or {}
        self._refresh_playlist(search=flt.get("search", ""), min_dur=flt.get("min_dur"), max_dur=flt.get("max_dur"),
                               availability=flt.get("availability", "all"), sort=flt.get("sort", "position"), reverse=bool(flt.get("reverse")))
        return ""

    @Slot(result=str)
    def playlistSummary(self) -> str:
        if not self._selection:
            return "{}"
        d = self._selection.summary(sm.free_space(self.downloadDir))
        d["title"] = self._pl_meta.get("title", "")
        d["new_since_sync"] = self._pl_meta.get("new_since_sync", 0)
        d["selected_duration_text"] = _fmt_dur(d["selected_duration"])
        return json.dumps(d)

    # ---------- naming / folders ----------
    def _naming(self, p: dict) -> fm.NamingOptions:
        return fm.NamingOptions(template=p.get("template") or "{title}", numbering=p.get("numbering", "none"), padding=int(p.get("padding", 3)),
                                start=int(p.get("start", 1)), prefix=p.get("prefix", ""), suffix=p.get("suffix", ""))

    @Slot(str, result=str)
    def previewNames(self, params: str) -> str:
        """Live filename preview. params: {template, numbering, padding, start, ext, items:[{title,channel,id,index}]}"""
        p = json.loads(params)
        bad = fm.validate_template(p.get("template") or "{title}")
        if bad:
            return json.dumps({"error": "Unknown field: " + ", ".join(bad), "names": []})
        items = [fm.ItemInfo(title=i.get("title", ""), video_id=i.get("id", ""), channel=i.get("channel", ""), resolution=p.get("resolution", ""),
                             playlist_index=i.get("index"), playlist_title=p.get("playlist", "")) for i in p.get("items", [])[:8]]
        d = p.get("dir") or self.downloadDir
        return json.dumps({"names": fm.plan_names(items, p.get("ext", "mp4"), d, self._naming(p)), "error": ""})

    @Slot(str, result=str)
    def checkDestination(self, params: str) -> str:
        p = json.loads(params)
        rep = sm.check_destination(p.get("path") or self.downloadDir, p.get("needed"), p.get("largest"), create=True)
        return json.dumps(asdict(rep))

    # ---------- queueing ----------
    @Slot(str, result=str)
    def enqueue(self, params: str) -> str:
        """params: {spec, naming, folder, items:[{url,video_id,title,channel,thumbnail,index}], playlist:{id,title}, schedule}"""
        p = json.loads(params)
        spec = fs.DownloadSpec(**{k: v for k, v in (p.get("spec") or {}).items() if k in fs.DownloadSpec.__dataclass_fields__})
        items = p.get("items") or []
        if not items:
            return json.dumps({"added": 0, "duplicates": 0, "error": "Nothing selected"})
        pl = p.get("playlist") or {}
        fol = p.get("folder") or {}
        base = fol.get("base") or self.downloadDir
        if not os.path.isabs(base):
            return json.dumps({"added": 0, "duplicates": 0, "error": "Choose a full folder path for the download location."})
        kind_dir = base
        try:
            dest = sm.layout_dir(kind_dir, playlist=pl.get("title") if fol.get("playlist_folder") else None,
                                 channel=items[0].get("channel") if fol.get("by_channel") else None,
                                 fmt=(spec.container if spec.kind == "video" else spec.audio_format) if fol.get("by_format") else None,
                                 resolution=(f"{spec.height}p" if spec.height else "best") if fol.get("by_resolution") and spec.kind == "video" else None,
                                 kind=spec.kind, by_date=bool(fol.get("by_date")), separate_av=bool(fol.get("separate_av")),
                                 custom=fol.get("custom") or None)
        except sm.UnsafePathError as e:
            return json.dumps({"added": 0, "duplicates": 0, "error": str(e)})
        rep = sm.check_destination(dest, create=True)
        if not rep.ok:
            return json.dumps({"added": 0, "duplicates": 0, "error": " ".join(rep.errors)})
        naming = self._naming(p.get("naming") or {})
        infos = [fm.ItemInfo(title=i.get("title", ""), video_id=i.get("video_id", ""), channel=i.get("channel", ""),
                             resolution=f"{spec.height}p" if spec.height else "", playlist_index=i.get("index"),
                             playlist_title=pl.get("title", "")) for i in items]
        existing_max = fm.highest_serial_in(dest) if naming.numbering == fm.NUM_CONTINUE_EXISTING else 0
        serials = fm.assign_serials(infos, naming, existing_max)
        sched = parse_when(p["schedule"]) if p.get("schedule") else None
        taken: set[str] = set()
        added = dups = 0
        warnings = list(rep.warnings)
        ext = spec.container if spec.kind == "video" else spec.audio_format
        blocked: list[dict] = []
        block_dups = self.settings.get_bool("block_duplicates") and not p.get("allow_duplicates")
        hist_rows = [dict(r) for r in self.history.recent_for_duplicates()] if block_dups else []
        queued_rows = [dict(r) for r in self.tasks.active_rows()] if block_dups else []
        batch_seen: dict = {}
        kind_name = spec.kind
        for it, info, ser in zip(items, infos, serials):
            if block_dups:
                dup = dd.find_duplicate(it, history_rows=hist_rows, queued_rows=queued_rows, batch_seen=batch_seen, kind=kind_name)
                if dup:
                    blocked.append({"title": it.get("title", ""), "reason": dup.reason, "match": dup.detail})
                    continue
            stem = fm.build_name(info, ser, naming)
            full = fm.unique_path(dest, stem, "" if ext == "original" else ext, taken)
            stem_final = os.path.splitext(os.path.basename(full))[0] if ext != "original" else os.path.basename(full)
            tid = self.tasks.add(url=it["url"], video_id=it.get("video_id"), title=it.get("title", ""), channel=it.get("channel", ""),
                                 thumbnail=it.get("thumbnail", ""), playlist_id=pl.get("id"), playlist_title=pl.get("title", ""),
                                 playlist_index=it.get("index"), dest_dir=dest, spec=asdict(spec), filename=stem_final.replace("%", "%%"),
                                 priority=int(p.get("priority", 0)), scheduled_at=sched)
            if tid is None:
                dups += 1
            else:
                added += 1
        if self._pl_meta.get("id") and pl.get("id") == self._pl_meta.get("id"):
            ids = [e.video_id for e in (self._selection.entries if self._selection else []) if e.video_id]
            self.playlists.save(pl["id"], pl.get("title", ""), self._pl_meta.get("url", ""), ids)
        self.queue.kick()
        self._refresh_tasks()
        return json.dumps({"added": added, "duplicates": dups, "blocked": blocked, "error": "", "warnings": warnings, "dest": dest})

    @Slot(result=str)
    def selectedPlaylistItems(self) -> str:
        if not self._selection:
            return "[]"
        return json.dumps([{"url": f"https://www.youtube.com/watch?v={e.video_id}", "video_id": e.video_id, "title": e.title,
                            "channel": e.channel, "thumbnail": e.thumbnail, "index": e.index, "duration": e.duration or 0}
                           for e in self._selection.selected() if e.available and e.video_id])

    @Slot(int, str)
    def taskAction(self, task_id: int, action: str):
        q = self.queue
        if action == "pause":
            q.pause(task_id)
        elif action == "resume":
            q.resume(task_id)
        elif action == "cancel":
            q.cancel(task_id)
        elif action == "retry":
            q.retry(task_id)
        elif action == "remove":
            q.cancel(task_id)
            self.tasks.remove(task_id)
        elif action == "up":
            self.tasks.move(task_id, -1)
        elif action == "down":
            self.tasks.move(task_id, 1)
        elif action == "priority":
            t = self.tasks.get(task_id)
            if t:
                self.tasks.update(task_id, priority=(t["priority"] + 1) % 3)
        elif action == "copy_url":
            t = self.tasks.get(task_id)
            if t:
                QGuiApplication.clipboard().setText(t["url"])
        elif action == "open_file":
            t = self.tasks.get(task_id)
            if t and t["output_path"]:
                self.openPath(t["output_path"])
        elif action == "open_folder":
            t = self.tasks.get(task_id)
            if t:
                self.openFolder(t["output_path"] or t["dest_dir"])
        self._refresh_tasks()

    @Slot(str)
    def bulkAction(self, action: str):
        q = self.queue
        {"pause_all": q.pause_all, "resume_all": q.resume_all, "retry_failed": q.retry_failed}.get(action, lambda: None)()
        if action == "clear_completed":
            self.tasks.clear_finished()
        if action == "cancel_queued":
            for t in self.tasks.list(("queued", "waiting", "paused")):
                q.cancel(t["id"])
        self._refresh_tasks()

    # ---------- files ----------
    @Slot(str)
    def openPath(self, path: str):
        if path and os.path.exists(path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        else:
            self.toast.emit("warning", "That file was moved or deleted.")

    @Slot(str)
    def openFolder(self, path: str):
        d = path if os.path.isdir(path) else os.path.dirname(path)
        if d and os.path.isdir(d):
            QDesktopServices.openUrl(QUrl.fromLocalFile(d))
        else:
            self.toast.emit("warning", "Folder not found.")

    @Slot(str)
    def copyText(self, text: str):
        QGuiApplication.clipboard().setText(text)

    # ---------- dashboard / history / library ----------
    @Slot(result=str)
    def dashboard(self) -> str:
        st = self.history.stats()
        c = self.tasks.counts()
        free = sm.free_space(self.downloadDir)
        recent = [{"title": r["title"], "kind": r["kind"], "date": r["completed_at"]} for r in self.history.search(limit=6)]
        return json.dumps({"videos": st["videos"], "audio": st["audio"], "playlists": st["playlists"], "bytes": st["bytes"],
                           "active": sum(c.get(s, 0) for s in ("downloading", "merging", "converting", "embedding", "analyzing")),
                           "pending": c.get("queued", 0) + c.get("waiting", 0) + c.get("paused", 0), "failed": c.get("failed", 0),
                           "speed": self.queue.total_speed(), "free": free, "recent": recent, "activity": self.history.daily_activity()})

    def _hist_rows(self, text="", kind="", sort="date"):
        rows = []
        for r in self.history.search(text, kind, sort):
            rows.append({"id": r["id"], "title": r["title"] or "", "channel": r["channel"] or "", "kind": r["kind"] or "", "format": r["format"] or "",
                         "quality": r["quality"] or "", "size": r["size_bytes"] or 0, "path": r["file_path"] or "", "url": r["url"] or "",
                         "date": r["completed_at"], "thumbnail": r["thumbnail"] or "", "exists": bool(r["file_path"] and os.path.exists(r["file_path"]))})
        return rows

    @Slot(str, str, str)
    def loadHistory(self, text: str, kind: str, sort: str):
        self._history_model.set_rows(self._hist_rows(text, kind, sort))

    @Slot(str, str, str)
    def loadLibrary(self, text: str, kind: str, sort: str):
        self._library_model.set_rows(self._hist_rows(text, kind, sort))

    @Slot(str, result=str)
    def exportHistory(self, path: str) -> str:
        try:
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(self.history.export_csv())
            return ""
        except OSError as e:
            return str(e)

    @Slot()
    def clearHistory(self):
        self.history.clear()
        self.loadHistory("", "", "date")
        self.statsChanged.emit()

    @Slot(int, bool)
    def deleteHistoryItem(self, hid: int, delete_file: bool):
        self.history.delete(hid, delete_file)
        self.loadHistory("", "", "date")
        self.loadLibrary("", "", "date")

    @Slot(str)
    def redownload(self, url: str):
        info = ut.classify(url)
        if info.valid:
            self.analyze(url, False)

    # ---------- presets ----------
    @Slot(result=str)
    def presetList(self) -> str:
        built = {k: v for k, v in fs.PRESETS.items()}
        return json.dumps({"builtin": built, "custom": self.presets.all()})

    @Slot(str, str)
    def savePreset(self, name: str, spec: str):
        if name.strip():
            sp = json.loads(spec)
            self.presets.save(name.strip(), sp.get("kind", "video"), sp)

    @Slot(str)
    def deletePreset(self, name: str):
        self.presets.delete(name)

    @Slot(float, str, str, result=str)
    def audioNote(self, source_abr: float, audio_format: str, bitrate: str) -> str:
        return fs.audio_quality_note(source_abr or None, audio_format, bitrate) or ""

    # ---------- converter ----------
    @Slot(str, result=str)
    def probeFile(self, path: str) -> str:
        p = QUrl(path).toLocalFile() if path.startswith("file:") else path
        try:
            i = mc.probe(p, self._ffmpeg_dir)
            return json.dumps({"ok": True, "duration": i["duration"], "size": i["size"], "has_video": i["has_video"], "has_audio": i["has_audio"],
                               "width": i["width"], "height": i["height"], "dur_text": _fmt_dur(i["duration"])})
        except Exception as e:  # noqa: BLE001
            return json.dumps({"ok": False, "error": str(e)[:200]})

    @Slot(str)
    def convertFiles(self, params: str):
        p = json.loads(params)
        files = [QUrl(f).toLocalFile() if f.startswith("file:") else f for f in p.get("files", [])]
        o = mc.ConvertOptions(**{k: v for k, v in (p.get("options") or {}).items() if k in mc.ConvertOptions.__dataclass_fields__})

        def work():
            res = mc.convert_batch(files, o, self._ffmpeg_dir)
            for src, dst, err in res:
                self.db.execute("INSERT INTO conversions(src,dst,operation,status,error) VALUES(?,?,?,?,?)",
                                (src, dst, o.target, "done" if dst else "failed", err))
            self.converterDone.emit(json.dumps([{"src": s, "dst": d, "error": e} for s, d, e in res]))

        threading.Thread(target=work, daemon=True, name="convert").start()

    # ---------- diagnostics / updates ----------
    @Slot()
    def runDiagnostics(self):
        def work():
            st = deps.check_all(self._ffmpeg_dir)
            self.diagnosticsReady.emit(json.dumps({
                "tools": [asdict(s) for s in st], "app_version": __version__, "free": sm.free_space(self.downloadDir),
                "db_version": self.db.version(), "log_dir": str(paths.log_dir()), "portable": paths.is_portable(),
                "errors": [dict(r) for r in self.db.query("SELECT scope,message,created_at FROM error_log ORDER BY id DESC LIMIT 20")]}))
        threading.Thread(target=work, daemon=True).start()

    @Slot(str, result=str)
    def exportDiagnostics(self, path: str) -> str:
        rep = deps.diagnostics_report(self.settings.all(), deps.check_all(self._ffmpeg_dir), sm.free_space(self.downloadDir), __version__)
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(rep, f, indent=2)
            return ""
        except OSError as e:
            return str(e)

    @Slot()
    def checkUpdates(self):
        def work():
            out = []
            try:
                ytd = deps.check_ytdlp().version
                for comp, cur, api in (("app", __version__, upd.APP_RELEASES_API), ("yt-dlp engine", ytd, upd.YTDLP_RELEASES_API)):
                    try:
                        u = upd.check_component(comp, cur, api)
                        out.append({"component": comp, "current": cur, "latest": u.latest, "available": u.available, "notes": u.notes})
                    except Exception as e:  # noqa: BLE001
                        out.append({"component": comp, "current": cur, "latest": "", "available": False, "notes": "", "error": str(e)[:120]})
            finally:
                self.updatesReady.emit(json.dumps(out))
        threading.Thread(target=work, daemon=True).start()

    @Slot(int, result=str)
    def engineLogHint(self, n: int) -> str:
        return ""

    def shutdown(self):
        self.queue.stop()
        self.db.close()

    @Slot(result=str)
    def playlistId(self) -> str:
        return self._pl_meta.get("id", "")
