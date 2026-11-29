import json
import time

import pytest

from app.core import downloader as dl
from app.database.connection import Database
from app.database.repositories import History, Playlists, Presets, Settings, Tasks, _csv_safe
from app.services.queue_service import QueueService
from app.services.recovery_service import recover


@pytest.fixture
def db(tmp_path):
    d = Database(tmp_path / "t.db")
    yield d
    d.close()


def test_migrations_idempotent(tmp_path):
    p = tmp_path / "m.db"
    d1 = Database(p)
    v = d1.version()
    d1.close()
    d2 = Database(p)
    assert d2.version() == v >= 1
    assert d2.migrate() == 0
    d2.close()


def test_settings_persist_across_restart(tmp_path):
    p = tmp_path / "s.db"
    d = Database(p)
    s = Settings(d)
    assert s.get("max_concurrent") == "2"
    s.set("max_concurrent", 5)
    s.set("theme", "light")
    d.close()
    s2 = Settings(Database(p))
    assert s2.get_int("max_concurrent") == 5 and s2.get("theme") == "light"
    s2.reset()
    assert s2.get("theme") == "system"


def test_settings_export_import(db):
    s = Settings(db)
    s.set("theme", "dark")
    s.set("window_geometry", "1,2,3,4")
    blob = s.export_json()
    assert "window_geometry" not in blob
    s.reset()
    assert s.import_json(blob) > 0 and s.get("theme") == "dark"
    with pytest.raises(ValueError):
        s.import_json("[1,2]")
    assert s.import_json(json.dumps({"evil": "x", "theme": "light"})) == 1  # unknown keys ignored


def test_task_duplicate_protection(db):
    t = Tasks(db)
    a = t.add(url="u", video_id="v1", dest_dir="/d", spec={})
    assert a and t.add(url="u", video_id="v1", dest_dir="/d", spec={}) is None
    assert t.add(url="u", video_id="v1", dest_dir="/other", spec={})
    t.update(a, status="completed")
    assert t.add(url="u", video_id="v1", dest_dir="/d", spec={})  # finished tasks do not block


def test_order_priority_move(db):
    t = Tasks(db)
    ids = [t.add(url="u", video_id=f"v{i}", dest_dir="/d", spec={}) for i in range(3)]
    assert [r["id"] for r in t.list()] == ids
    t.move(ids[2], -1)
    assert [r["id"] for r in t.list()] == [ids[0], ids[2], ids[1]]
    t.update(ids[1], priority=2)
    assert t.list()[0]["id"] == ids[1]
    with pytest.raises(ValueError):
        t.update(ids[0], hacked="x")


def test_recovery_requeues_interrupted(db):
    t = Tasks(db)
    a = t.add(url="u", video_id="a", dest_dir="/d", spec={})
    b = t.add(url="u", video_id="b", dest_dir="/d", spec={})
    c = t.add(url="u", video_id="c", dest_dir="/d", spec={})
    t.update(a, status="downloading")
    t.update(b, status="merging")
    t.update(c, status="paused")
    info = recover(t)
    assert info == {"requeued": 2, "paused_kept": 1}
    assert t.get(a)["status"] == "queued" and t.get(c)["status"] == "paused"


def test_history_stats_search_csv_and_missing(db, tmp_path):
    h = History(db)
    f = tmp_path / "a.mp3"
    f.write_text("x")
    h.add(video_id="v1", title="=HYPERLINK(evil)", kind="audio", format="mp3", size_bytes=10, file_path=str(f), playlist_id="p")
    h.add(video_id="v2", title="Video", kind="video", format="mp4", size_bytes=30, file_path=str(tmp_path / "gone.mp4"))
    st = h.stats()
    assert st["total"] == 2 and st["bytes"] == 40 and st["audio"] == 1 and st["videos"] == 1 and st["playlists"] == 1
    assert h.downloaded_ids() == {"v1", "v2"}
    assert len(h.search("Vid")) == 1 and len(h.search(kind="audio")) == 1
    assert len(h.missing_files()) == 1
    csv_text = h.export_csv()
    assert "'=HYPERLINK" in csv_text and ",=HYPERLINK" not in csv_text
    assert _csv_safe("-1+1") == "'-1+1"
    h.clear()
    assert f.exists() and h.stats()["total"] == 0  # clearing history never deletes files


def test_history_delete_with_file(db, tmp_path):
    h = History(db)
    f = tmp_path / "a.mp3"
    f.write_text("x")
    i = h.add(video_id="v", title="t", file_path=str(f))
    h.delete(i, delete_file=True)
    assert not f.exists()


def test_presets_and_playlist_sync(db):
    p = Presets(db)
    p.save("mine", "audio", {"audio_format": "flac"})
    assert p.all()["mine"]["audio_format"] == "flac"
    p.delete("mine")
    assert p.all() == {}
    pl = Playlists(db)
    pl.save("PL1", "T", "u", ["a", "b"])
    assert pl.new_since_last_sync("PL1", ["a", "b", "c", "d"]) == ["c", "d"]
    assert pl.new_since_last_sync("nope", ["a"]) == []


def wait_for(cond, timeout=8.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


def fake_runner_factory(behaviour):
    def runner(url, spec, outtmpl, control, on_progress, **kw):
        return behaviour(url, spec, outtmpl, control, on_progress)
    return runner


def make_file_runner(tmp_path):
    def beh(url, spec, outtmpl, control, on_progress):
        out = outtmpl.replace("%(ext)s", "mp4")
        for p in (10, 60, 100):
            on_progress({"state": "downloading", "downloaded": p, "total": 100, "progress": p, "speed": 1000, "eta": 1})
        with open(out, "wb") as fh:
            fh.write(b"0" * 64)
        return dl.Result(True, out)
    return beh


def test_queue_runs_and_records_history(db, tmp_path):
    q = QueueService(db, runner=fake_runner_factory(make_file_runner(tmp_path)))
    q.start()
    try:
        tid = q.tasks.add(url="https://youtu.be/aaaaaaaaaaa", video_id="aaaaaaaaaaa", title="T", dest_dir=str(tmp_path), filename="T", spec={"kind": "video", "height": 720})
        q.kick()
        assert wait_for(lambda: q.tasks.get(tid)["status"] == "completed")
        row = q.tasks.get(tid)
        assert row["output_path"].endswith("T.mp4") and row["progress"] == 100
        assert wait_for(lambda: q.history.find_by_video("aaaaaaaaaaa"))
    finally:
        q.stop()


def test_queue_respects_concurrency(db, tmp_path):
    state = {"now": 0, "peak": 0}
    import threading
    lock = threading.Lock()

    def beh(url, spec, outtmpl, control, on_progress):
        with lock:
            state["now"] += 1
            state["peak"] = max(state["peak"], state["now"])
        time.sleep(0.3)
        with lock:
            state["now"] -= 1
        return dl.Result(True, None)
    Settings(db).set("max_concurrent", 2)
    q = QueueService(db, runner=fake_runner_factory(beh))
    q.start()
    try:
        ids = [q.tasks.add(url="u", video_id=f"v{i}", dest_dir=str(tmp_path), spec={}) for i in range(5)]
        q.kick()
        assert wait_for(lambda: all(q.tasks.get(i)["status"] == "completed" for i in ids), 15)
        assert state["peak"] == 2
    finally:
        q.stop()


def test_pause_resume_cancel(db, tmp_path):
    def beh(url, spec, outtmpl, control, on_progress):
        for _ in range(200):
            if control.requested:
                return dl.Result(False, status="paused" if control.mode == "pause" else "cancelled")
            time.sleep(0.02)
        return dl.Result(True, None)
    q = QueueService(db, runner=fake_runner_factory(beh))
    q.start()
    try:
        tid = q.tasks.add(url="u", video_id="p1", dest_dir=str(tmp_path), spec={}, filename="p1")
        q.kick()
        assert wait_for(lambda: q.tasks.get(tid)["status"] == "downloading")
        q.pause(tid)
        assert wait_for(lambda: q.tasks.get(tid)["status"] == "paused")
        q.resume(tid)
        assert wait_for(lambda: q.tasks.get(tid)["status"] == "downloading")
        q.cancel(tid)
        assert wait_for(lambda: q.tasks.get(tid)["status"] == "cancelled")
        q.retry(tid)
        assert q.tasks.get(tid)["status"] in ("queued", "downloading")
    finally:
        q.stop()


def test_retry_with_backoff_then_fail(db, tmp_path):
    calls = {"n": 0}

    def beh(url, spec, outtmpl, control, on_progress):
        calls["n"] += 1
        return dl.Result(False, status="failed", error="net", error_code="network", retryable=True)
    Settings(db).set("retry_limit", 2)
    q = QueueService(db, runner=fake_runner_factory(beh), backoff_base=0.01)
    q.start()
    try:
        tid = q.tasks.add(url="u", video_id="r1", dest_dir=str(tmp_path), spec={})
        q.kick()
        assert wait_for(lambda: q.tasks.get(tid)["status"] == "failed", 10)
        assert calls["n"] == 3  # first try + 2 retries
    finally:
        q.stop()


def test_non_retryable_fails_immediately(db, tmp_path):
    q = QueueService(db, runner=fake_runner_factory(lambda *a: dl.Result(False, status="failed", error="private", error_code="private", retryable=False)))
    q.start()
    try:
        tid = q.tasks.add(url="u", video_id="n1", dest_dir=str(tmp_path), spec={})
        q.kick()
        assert wait_for(lambda: q.tasks.get(tid)["status"] == "failed")
        assert q.tasks.get(tid)["attempts"] == 1
    finally:
        q.stop()


def test_scheduled_task_waits(db, tmp_path):
    q = QueueService(db, runner=fake_runner_factory(lambda *a: dl.Result(True, None)))
    q.start()
    try:
        tid = q.tasks.add(url="u", video_id="s1", dest_dir=str(tmp_path), spec={}, scheduled_at="2999-01-01 00:00:00")
        q.kick()
        time.sleep(1.5)
        assert q.tasks.get(tid)["status"] == "waiting"
        q.tasks.update(tid, scheduled_at="2000-01-01 00:00:00")
        q.kick()
        assert wait_for(lambda: q.tasks.get(tid)["status"] == "completed")
    finally:
        q.stop()


def test_integrity_check_failure_marks_failed(db, tmp_path):
    f = tmp_path / "x.mp4"
    f.write_bytes(b"junk")
    q = QueueService(db, runner=fake_runner_factory(lambda *a: dl.Result(True, str(f))), verify=lambda p: (False, "no streams"))
    q.start()
    try:
        tid = q.tasks.add(url="u", video_id="i1", dest_dir=str(tmp_path), spec={})
        q.kick()
        assert wait_for(lambda: q.tasks.get(tid)["status"] == "failed")
        assert "Integrity" in q.tasks.get(tid)["error"]
        assert not q.history.find_by_video("i1")
    finally:
        q.stop()


def test_restart_recovery_end_to_end(tmp_path):
    p = tmp_path / "r.db"
    d = Database(p)
    t = Tasks(d)
    tid = t.add(url="u", video_id="x", dest_dir=str(tmp_path), spec={})
    t.update(tid, status="downloading", progress=42)
    d.close()  # simulated crash
    d2 = Database(p)
    assert recover(Tasks(d2))["requeued"] == 1
    q = QueueService(d2, runner=fake_runner_factory(lambda *a: dl.Result(True, None)))
    q.start()
    try:
        assert wait_for(lambda: q.tasks.get(tid)["status"] == "completed")
    finally:
        q.stop()
        d2.close()
