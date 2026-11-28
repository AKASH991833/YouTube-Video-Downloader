import threading

import pytest

from app.core import downloader as dl
from app.core.extractor import Cancelled, ExtractionError, Extractor, map_error
from app.core.format_selector import DownloadSpec


class FakeYDL:
    calls = 0
    fail_with = None
    fail_times = 0
    info = {"id": "abc", "title": "T", "formats": []}

    def __init__(self, opts):
        self.opts = opts

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def extract_info(self, url, download=False):
        type(self).calls += 1
        if type(self).fail_with and type(self).calls <= type(self).fail_times:
            raise Exception(type(self).fail_with)
        if download:
            for h in self.opts.get("progress_hooks", []):
                h({"status": "downloading", "downloaded_bytes": 50, "total_bytes": 100, "speed": 10, "eta": 5})
                h({"status": "finished", "downloaded_bytes": 100})
            return {"requested_downloads": [{"filepath": "/nonexistent/out.mp4"}]}
        return dict(type(self).info)

    def sanitize_info(self, i):
        return i

    def prepare_filename(self, info):
        return "/nonexistent/out.mp4"


@pytest.fixture(autouse=True)
def reset():
    FakeYDL.calls = 0
    FakeYDL.fail_with = None
    FakeYDL.fail_times = 0


@pytest.mark.parametrize("msg,code,retry", [
    ("ERROR: Private video. Sign in", "private", False),
    ("Video unavailable", "unavailable", False),
    ("This video has been removed by the uploader", "deleted", False),
    ("Unable to download webpage: <urlopen error [Errno -2] Name or service not known>", "network", True),
    ("getaddrinfo failed", "dns", True),
    ("HTTP Error 429: Too Many Requests", "ratelimit", True),
    ("The read operation timed out", "timeout", True),
    ("Requested format is not available", "format", False),
    ("No space left on device", "disk", False),
    ("Permission denied: '/x'", "permission", False),
    ("ffmpeg exited with code 1", "ffmpeg", False),
    ("This video is DRM protected", "drm", False),
    ("Unsupported URL: https://x", "unsupported", False),
    ("Sign in to confirm your age", "age", False),
    ("Unable to extract uploader id", "engine_outdated", True),
    ("weird thing", "unknown", True),
])
def test_error_mapping(msg, code, retry):
    fe = map_error(msg)
    assert fe.code == code and fe.retryable is retry and fe.message


def test_extract_and_cache():
    e = Extractor(ydl_factory=FakeYDL)
    assert e.extract("u")["id"] == "abc"
    e.extract("u")
    assert FakeYDL.calls == 1  # second call served from cache
    e.extract("u", use_cache=False)
    assert FakeYDL.calls == 2


def test_extract_retries_transient(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    FakeYDL.fail_with, FakeYDL.fail_times = "timed out", 2
    assert Extractor(ydl_factory=FakeYDL).extract("u", retries=2)["id"] == "abc"
    assert FakeYDL.calls == 3


def test_extract_no_retry_for_private():
    FakeYDL.fail_with, FakeYDL.fail_times = "Private video", 99
    with pytest.raises(ExtractionError) as ei:
        Extractor(ydl_factory=FakeYDL).extract("u", retries=3)
    assert FakeYDL.calls == 1 and ei.value.friendly.code == "private"


def test_extract_cancel():
    ev = threading.Event()
    ev.set()
    with pytest.raises(Cancelled):
        Extractor(ydl_factory=FakeYDL).extract("u", cancel=ev)


def test_extract_flat_options():
    seen = {}

    class Spy(FakeYDL):
        def __init__(self, opts):
            seen.update(opts)
            super().__init__(opts)
    Extractor(ydl_factory=Spy).extract("u", flat=True)
    assert seen["extract_flat"] == "in_playlist" and seen["noplaylist"] is False and seen["cookiefile"] is None
    seen.clear()
    Extractor(ydl_factory=Spy).extract("u2", flat=False)
    assert seen["noplaylist"] is True


def test_download_progress_and_result():
    events = []
    r = dl.run_download("u", DownloadSpec(), "/tmp/x.%(ext)s", dl.Control(), events.append, ydl_factory=FakeYDL)
    assert r.ok and r.path == "/nonexistent/out.mp4"
    assert any(e.get("state") == "downloading" and e["progress"] == 50 for e in events)
    assert any(e.get("state") == "merging" for e in events)


def test_download_pause_and_cancel():
    c = dl.Control()
    c.pause()
    assert dl.run_download("u", DownloadSpec(), "x", c, lambda e: None, ydl_factory=FakeYDL).status == "paused"
    c2 = dl.Control()
    c2.cancel()
    assert dl.run_download("u", DownloadSpec(), "x", c2, lambda e: None, ydl_factory=FakeYDL).status == "cancelled"


def test_download_failure_mapped():
    FakeYDL.fail_with, FakeYDL.fail_times = "Private video", 9
    r = dl.run_download("u", DownloadSpec(), "x", dl.Control(), lambda e: None, ydl_factory=FakeYDL)
    assert r.status == "failed" and r.error_code == "private" and not r.retryable


def test_remove_partials_only_matching_stem(tmp_path):
    (tmp_path / "Song.f137.mp4.part").write_text("x")
    (tmp_path / "Song.mp4.ytdl").write_text("x")
    (tmp_path / "Other.mp4.part").write_text("x")
    (tmp_path / "Song.mp4").write_text("finished")
    assert dl.remove_partials(str(tmp_path), "Song") == 2
    assert (tmp_path / "Other.mp4.part").exists() and (tmp_path / "Song.mp4").exists()
    assert dl.remove_partials(str(tmp_path), "") == 0
