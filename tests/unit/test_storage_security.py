import os

import pytest

from app.core import storage_manager as sm
from app.core.filename_manager import sanitize
from app.database.repositories import redact


def test_ensure_within_blocks_traversal(tmp_path):
    with pytest.raises(sm.UnsafePathError):
        sm.ensure_within(str(tmp_path), "../outside")
    with pytest.raises(sm.UnsafePathError):
        sm.ensure_within(str(tmp_path), "a/../../outside")
    assert sm.ensure_within(str(tmp_path), "ok/sub").startswith(str(tmp_path.resolve()))


def test_symlink_escape_blocked(tmp_path):
    out = tmp_path / "outside"
    out.mkdir()
    base = tmp_path / "base"
    base.mkdir()
    os.symlink(out, base / "link")
    with pytest.raises(sm.UnsafePathError):
        sm.ensure_within(str(base), "link/file")


def test_layout_dir_sanitizes_hostile_playlist_name(tmp_path):
    d = sm.layout_dir(str(tmp_path), playlist="../../etc", channel="..\\..\\x")
    assert d.startswith(str(tmp_path.resolve()))


def test_layout_dir_options(tmp_path):
    d = sm.layout_dir(str(tmp_path), playlist="Hindi Songs", separate_av=True, kind="audio", fmt="mp3")
    rel = os.path.relpath(d, tmp_path.resolve()).split(os.sep)
    assert rel == ["Audio", "Hindi Songs", "MP3"]
    assert sm.layout_dir(str(tmp_path)) == str(tmp_path.resolve())


def test_check_destination_ok_and_free_space(tmp_path):
    r = sm.check_destination(str(tmp_path), needed_bytes=1024)
    assert r.ok and r.free_bytes and r.free_bytes > 1024


def test_check_destination_not_enough_space(tmp_path):
    r = sm.check_destination(str(tmp_path), needed_bytes=10**18)
    assert not r.ok and any("space" in e.lower() for e in r.errors)


def test_check_destination_creates_and_rejects(tmp_path):
    target = tmp_path / "new" / "deep"
    assert not sm.check_destination(str(target)).ok
    assert sm.check_destination(str(target), create=True).ok and target.is_dir()
    assert not sm.check_destination("relative/path").ok
    assert not sm.check_destination("").ok


def test_check_destination_no_permission(tmp_path):
    if not hasattr(os, "geteuid"):
        pytest.skip("POSIX permission semantics only")
    if os.geteuid() == 0:
        pytest.skip("root ignores permissions")
    ro = tmp_path / "ro"
    ro.mkdir()
    ro.chmod(0o500)
    try:
        r = sm.check_destination(str(ro))
        assert not r.ok and any("permission" in e.lower() for e in r.errors)
    finally:
        ro.chmod(0o700)


def test_safe_remove_only_inside_app_temp(tmp_path):
    app_tmp = tmp_path / "apptmp"
    app_tmp.mkdir()
    inside = app_tmp / "x.part"
    inside.write_text("1")
    outside = tmp_path / "user_file.mp4"
    outside.write_text("keep")
    assert sm.safe_remove_temp(str(inside), str(app_tmp))
    assert not sm.safe_remove_temp(str(outside), str(app_tmp))
    assert outside.exists()
    assert not sm.safe_remove_temp(str(app_tmp), str(app_tmp))  # never the root itself


def test_fat32_warning(monkeypatch, tmp_path):
    monkeypatch.setattr(sm, "filesystem_name", lambda p: "vfat")
    r = sm.check_destination(str(tmp_path), largest_file=5 * 1024**3)
    assert any("FAT32" in w for w in r.warnings)
    r2 = sm.check_destination(str(tmp_path), largest_file=100)
    assert not any("FAT32" in w for w in r2.warnings)


def test_redact_secrets():
    t = redact("Cookie: SID=abc123; token=xyz https://x/y?key=SECRET&a=1 password=hunter2")
    for s in ("abc123", "xyz", "SECRET", "hunter2"):
        assert s not in t


def test_sanitize_blocks_dotdot_names():
    assert sanitize("..") == "untitled"
    assert os.sep not in sanitize("a/b")


def test_subprocess_never_uses_shell():
    import pathlib
    import re
    root = pathlib.Path(__file__).resolve().parents[2] / "app"
    for f in root.rglob("*.py"):
        txt = f.read_text(encoding="utf-8")
        assert not re.search(r"shell\s*=\s*True", txt), f
        assert "os.system(" not in txt, f
        assert not re.search(r"(?<![.\w])(eval|exec)\(", txt), f
