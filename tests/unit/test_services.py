import hashlib
import json
import os

import pytest

from app.services import dependency_service as deps
from app.services import update_service as upd
from app.services.clipboard_service import ClipboardWatcher
from app.services.scheduler_service import parse_when
from app.utils.i18n import Translator


def test_version_compare():
    assert upd.is_newer("v1.2.0", "1.1.9") and not upd.is_newer("1.0.0", "1.0.0")
    assert upd.is_newer("2026.10.22", "2026.10.21") and not upd.is_newer("v0.9", "1.0")
    assert upd.version_tuple("v1.2.3-beta") == (1, 2, 3)


def test_allowed_urls():
    assert upd.allowed_url("https://github.com/x/y/releases/download/v1/a.exe")
    assert upd.allowed_url("https://objects.githubusercontent.com/a")
    assert not upd.allowed_url("http://github.com/a")
    assert not upd.allowed_url("https://github.com.evil.example/a")
    assert not upd.allowed_url("https://evil.example/a.exe")
    assert not upd.allowed_url("file:///etc/passwd")


def test_check_component_parses_release():
    data = {"tag_name": "v1.1.0", "body": "notes", "assets": [
        {"name": "Setup.exe", "browser_download_url": "https://github.com/a/Setup.exe"},
        {"name": "SHA256SUMS.txt", "browser_download_url": "https://github.com/a/SHA256SUMS.txt"}]}
    u = upd.check_component("app", "1.0.0", "https://api.github.com/x", fetch=lambda url: data)
    assert u.available and u.asset_url.endswith("Setup.exe") and u.checksum_url.endswith("SHA256SUMS.txt") and u.notes == "notes"
    assert not upd.check_component("app", "1.1.0", "u", fetch=lambda url: data).available


def _bytes_map(content: bytes, name="Setup.exe", good=True):
    h = hashlib.sha256(content if good else b"other").hexdigest()
    sums = f"{h}  {name}\n".encode()
    return lambda u: sums if u.endswith("SHA256SUMS.txt") else content


def test_verified_download_ok(tmp_path):
    p = upd.download_verified("https://github.com/a/Setup.exe", "https://github.com/a/SHA256SUMS.txt", str(tmp_path), fetch_bytes=_bytes_map(b"data"))
    assert open(p, "rb").read() == b"data" and not list(tmp_path.glob("*.download"))


def test_verified_download_bad_checksum_discarded(tmp_path):
    with pytest.raises(ValueError):
        upd.download_verified("https://github.com/a/Setup.exe", "https://github.com/a/SHA256SUMS.txt", str(tmp_path), fetch_bytes=_bytes_map(b"data", good=False))
    assert os.listdir(tmp_path) == []


def test_download_rejects_foreign_host_and_bad_names(tmp_path):
    with pytest.raises(ValueError):
        upd.download_verified("https://evil.example/Setup.exe", "https://github.com/a/SHA256SUMS.txt", str(tmp_path), fetch_bytes=lambda u: b"")
    with pytest.raises(ValueError):
        upd.download_verified("https://github.com/a/", "https://github.com/a/SHA256SUMS.txt", str(tmp_path), fetch_bytes=lambda u: b"")


def test_engine_rollback(tmp_path):
    live = tmp_path / "engine"
    live.mkdir()
    (live / "v.txt").write_text("old")
    new = tmp_path / "new"
    new.mkdir()
    (new / "v.txt").write_text("new")
    assert not upd.install_engine_with_rollback(str(new), str(live), lambda: False)
    assert (live / "v.txt").read_text() == "old"
    assert upd.install_engine_with_rollback(str(new), str(live), lambda: True)
    assert (live / "v.txt").read_text() == "new"


def test_manifest_verification(tmp_path):
    (tmp_path / "ffmpeg.exe").write_bytes(b"A")
    (tmp_path / "bad.exe").write_bytes(b"B")
    m = tmp_path / "manifest.json"
    m.write_text(json.dumps({"files": {"ffmpeg.exe": hashlib.sha256(b"A").hexdigest(), "bad.exe": "0" * 64, "gone.exe": "1" * 64}}))
    res = {n: (ok, why) for n, ok, why in deps.verify_manifest(m, tmp_path)}
    assert res["ffmpeg.exe"][0] and not res["bad.exe"][0] and res["gone.exe"][1] == "missing"
    assert deps.verify_manifest(tmp_path / "nope.json", tmp_path)[0][1] is False


def test_dependency_detection_missing_tool(tmp_path, monkeypatch):
    monkeypatch.setattr("shutil.which", lambda n: None)
    s = deps.check_ffmpeg("ffmpeg", str(tmp_path))
    assert not s.found and not s.ok and "Repair" in s.detail
    assert deps.check_ytdlp().found


def test_diagnostics_report_is_privacy_safe():
    tools = [deps.ToolStatus("ffmpeg", True, "/home/akash/secret/ffmpeg", "6.0", True)]
    rep = deps.diagnostics_report({"download_dir": "/home/akash/Music", "theme": "dark", "window_geometry": "1,2,3,4"}, tools, 5, "1.0")
    blob = json.dumps(rep)
    assert "akash" not in blob and '"download_dir"' not in blob and rep["settings"]["theme"] == "dark"


def test_clipboard_watcher():
    w = ClipboardWatcher(enabled=False)
    assert w.offer("https://youtu.be/dQw4w9WgXcQ") is None
    w.enabled = True
    assert w.offer("hello") is None
    assert w.offer("https://youtu.be/dQw4w9WgXcQ")
    assert w.offer("https://youtu.be/dQw4w9WgXcQ") is None  # not offered twice
    assert w.offer("https://example.com/page") is None


def test_parse_when():
    from datetime import datetime
    now = datetime(2026, 1, 1, 10, 0)
    assert parse_when("11:30", now) == "2026-01-01 11:30:00"
    assert parse_when("09:00", now) == "2026-01-02 09:00:00"
    assert parse_when("2026-02-03 04:05", now) == "2026-02-03 04:05:00"
    with pytest.raises(ValueError):
        parse_when("soon", now)


def test_i18n_hindi_and_fallback(tmp_path):
    t = Translator("hi")
    assert t.t("nav.home") == "होम" and t.t("nonexistent.key") == "nonexistent.key"
    t.set_language("en")
    assert t.t("nav.home") == "Home"
    t.set_language("xx")
    assert t.lang == "en"
    assert Translator().missing_keys("hi") == []
