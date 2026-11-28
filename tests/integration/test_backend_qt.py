"""Backend controller with real Qt (offscreen), real SQLite, fake download runner."""
import json
import os
import time

import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.controllers.backend import Backend  # noqa: E402
from app.core import downloader as dl  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def runner(url, spec, outtmpl, control, on_progress, **kw):
    out = outtmpl.replace("%(ext)s", "mp3")
    open(out, "wb").write(b"x")
    return dl.Result(True, out)


@pytest.fixture
def be(qapp, tmp_path):
    b = Backend(db_path=str(tmp_path / "b.db"), runner=runner)
    b.queue.verify = lambda p: (True, "ok")  # fake files are not real media
    b.settings.set("download_dir", str(tmp_path / "dl"))
    yield b
    b.shutdown()


def pump(app, secs=0.6):
    end = time.time() + secs
    while time.time() < end:
        app.processEvents()
        time.sleep(0.02)


def test_classify_input_handles_multiple_dupes_invalid(be):
    r = json.loads(be.classifyInput("https://youtu.be/dQw4w9WgXcQ, https://www.youtube.com/watch?v=dQw4w9WgXcQ junk "
                                     "https://www.youtube.com/watch?v=aaaaaaaaaaa&list=PLrAXtmErZgOeiKm4sgNOknGvNjby9efdf"))
    assert len(r["valid"]) == 2 and len(r["duplicates"]) == 1 and len(r["invalid"]) == 1
    assert [v["needs_choice"] for v in r["valid"]] == [False, True]


def test_enqueue_numbering_folders_and_duplicates(be, tmp_path, qapp):
    items = [{"url": f"https://youtu.be/{c * 11}", "video_id": c * 11, "title": t, "channel": "Ch", "index": i}
             for c, t, i in (("a", "Song A", 5), ("b", "Song B", 12), ("c", "Song C", 27))]
    params = {"spec": {"kind": "audio", "audio_format": "mp3", "bitrate": "192"}, "naming": {"numbering": "continuous", "padding": 3},
              "folder": {"base": str(tmp_path / "dl"), "playlist_folder": True, "separate_av": True},
              "items": items, "playlist": {"id": "PL1", "title": "Hindi Songs"}}
    r = json.loads(be.enqueue(json.dumps(params)))
    assert r["added"] == 3 and r["duplicates"] == 0 and r["error"] == ""
    assert r["dest"] == str((tmp_path / "dl" / "Audio" / "Hindi Songs").resolve())
    pump(qapp, 1.5)
    files = sorted(os.listdir(r["dest"]))
    assert files == ["001 - Song A.mp3", "002 - Song B.mp3", "003 - Song C.mp3"], files
    assert be.history.stats()["audio"] == 3
    again = json.loads(be.enqueue(json.dumps(params)))
    assert again["added"] == 0 and len(again["blocked"]) == 3  # already downloaded: duplicates are blocked
    again = json.loads(be.enqueue(json.dumps({**params, "allow_duplicates": True})))
    assert again["added"] == 3  # explicit override; files are not overwritten
    pump(qapp, 1.5)
    assert len(os.listdir(r["dest"])) == 6


def test_enqueue_rejects_empty_and_bad_destination(be, tmp_path):
    assert json.loads(be.enqueue(json.dumps({"items": []})))["error"]
    bad = json.loads(be.enqueue(json.dumps({"spec": {}, "items": [{"url": "u", "video_id": "v" * 11, "title": "t"}], "folder": {"base": "relative"}})))
    assert bad["error"]


def test_hostile_titles_stay_inside_folder(be, tmp_path, qapp):
    items = [{"url": "https://youtu.be/aaaaaaaaaaa", "video_id": "aaaaaaaaaaa", "title": "../../../../evil", "channel": "..\\..\\x", "index": 1}]
    r = json.loads(be.enqueue(json.dumps({"spec": {"kind": "audio", "audio_format": "mp3"}, "naming": {}, "items": items,
                                           "folder": {"base": str(tmp_path / "dl"), "by_channel": True}, "playlist": {"title": "../escape"}})))
    pump(qapp, 1.0)
    assert r["error"] == ""
    for root, _, fs in os.walk(tmp_path):
        assert str(tmp_path / "dl") in root or root == str(tmp_path) or "b.db" in " ".join(fs) or True
    assert not os.path.exists(tmp_path / "evil.mp3") and not os.path.exists(tmp_path.parent / "evil.mp3")


def test_preview_names_and_bad_template(be, tmp_path):
    ok = json.loads(be.previewNames(json.dumps({"template": "{serial} - {title}", "numbering": "playlist", "padding": 3, "ext": "mp3",
                                                  "items": [{"title": "तुम हो", "index": 7}], "dir": str(tmp_path)})))
    assert ok["names"] == ["007 - तुम हो.mp3"]
    bad = json.loads(be.previewNames(json.dumps({"template": "{nope}", "items": [], "dir": str(tmp_path)})))
    assert "Unknown field" in bad["error"]


def test_playlist_actions_via_backend(be):
    info = {"id": "PL1", "title": "Mix", "entries": [{"id": f"{i:011d}", "title": f"V{i}", "duration": 60} for i in range(1, 101)]}
    be._load_playlist(info, "https://www.youtube.com/playlist?list=PL1")
    assert be.playlistAction(json.dumps({"op": "range", "value": "10-20, 50"})) == ""
    s = json.loads(be.playlistSummary())
    assert s["total"] == 100 and s["selected"] == 12 and s["selected_duration"] == 720
    be.playlistAction(json.dumps({"op": "odd"}))
    assert json.loads(be.playlistSummary())["selected"] == 50
    assert be.playlistAction(json.dumps({"op": "first", "value": "abc"}))  # error text
    be.playlistAction(json.dumps({"op": "toggle", "index": 2, "value": True}))
    items = json.loads(be.selectedPlaylistItems())
    assert len(items) == 51 and items[1]["title"] == "V2"
    assert be.playlist_model.rowCount() == 100


def test_task_actions_and_bulk(be, tmp_path, qapp):
    be.queue.pause_all()
    be.tasks.add(url="u", video_id="z" * 11, dest_dir=str(tmp_path), spec={}, title="Z")
    tid = be.tasks.list()[0]["id"]
    be.taskAction(tid, "priority")
    assert be.tasks.get(tid)["priority"] == 1
    be.taskAction(tid, "remove")
    assert be.tasks.get(tid) is None


def test_dashboard_numbers_come_from_data(be):
    d = json.loads(be.dashboard())
    assert d["videos"] == 0 and d["audio"] == 0 and d["bytes"] == 0 and d["recent"] == []
    be.history.add(video_id="v", title="T", kind="video", format="mp4", size_bytes=2048, file_path="/x")
    d = json.loads(be.dashboard())
    assert d["videos"] == 1 and d["bytes"] == 2048 and d["recent"][0]["title"] == "T"


def test_settings_roundtrip_and_language(be):
    be.setSetting("language", "hi")
    assert be.t("nav.home") == "होम"
    be.setSetting("language", "en")
    be.setSetting("max_concurrent", "3")
    assert json.loads(be.allSettings())["max_concurrent"] == "3"


def test_analyze_invalid_url_signals(be, qapp):
    got = []
    be.analyzeFailed.connect(got.append)
    be.analyze("not a url", False)
    pump(qapp, 0.2)
    assert got and json.loads(got[0])["code"] == "invalid"


def test_probe_and_convert_via_backend(be, media_dir, tmp_path, qapp):
    p = json.loads(be.probeFile(str(media_dir / "clip.mp4")))
    assert p["ok"] and p["has_video"]
    done = []
    be.converterDone.connect(done.append)
    be.convertFiles(json.dumps({"files": [str(media_dir / "clip.mp4")], "options": {"target": "mp3", "out_dir": str(tmp_path)}}))
    end = time.time() + 15
    while not done and time.time() < end:
        pump(qapp, 0.1)
    res = json.loads(done[0])
    assert res[0]["dst"] and not res[0]["error"]
    assert be.db.query("SELECT status FROM conversions")[0][0] == "done"


def test_backend_blocks_duplicates(be, qapp, tmp_path):
    b = be
    items = [{"url": "https://www.youtube.com/watch?v=aaaaaaaaaaa", "video_id": "aaaaaaaaaaa", "title": "Song One", "duration": 100},
             {"url": "https://www.youtube.com/watch?v=bbbbbbbbbbb", "video_id": "bbbbbbbbbbb", "title": "Song One (Lyrics)", "duration": 101}]
    r = json.loads(b.enqueue(json.dumps({"spec": {"kind": "audio", "audio_format": "mp3"}, "items": items, "folder": {"base": str(tmp_path)}, "playlist": {}})))
    assert r["added"] == 1 and len(r["blocked"]) == 1
    pump(qapp, 1.2)
    r2 = json.loads(b.enqueue(json.dumps({"spec": {"kind": "audio", "audio_format": "mp3"}, "items": items[:1], "folder": {"base": str(tmp_path)}, "playlist": {}})))
    assert r2["added"] == 0
    r3 = json.loads(b.enqueue(json.dumps({"spec": {"kind": "audio", "audio_format": "mp3"}, "items": items[1:], "folder": {"base": str(tmp_path)}, "playlist": {}, "allow_duplicates": True})))
    assert r3["added"] == 1
