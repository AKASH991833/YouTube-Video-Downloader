"""Runs the real yt-dlp engine against a local HTTP server serving generated media (no internet, no third-party content)."""
import os
import shutil
import threading
import time

import pytest

from app.core import downloader as dl
from app.core import media_converter as mc
from app.core.extractor import Extractor
from app.core.format_selector import DownloadSpec

yt_dlp = pytest.importorskip("yt_dlp")
pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg missing")


def test_extract_real_metadata(http_server):
    info = Extractor().extract(f"{http_server}/clip.mp4", use_cache=False)
    assert info.get("formats") and info["formats"][0].get("ext") == "mp4"


def test_real_video_download(http_server, tmp_path):
    ev = []
    spec = DownloadSpec(kind="video", container="original", embed_thumbnail=False, embed_metadata=False)
    r = dl.run_download(f"{http_server}/clip.mp4", spec, str(tmp_path / "Local Clip.%(ext)s"), dl.Control(), ev.append)
    assert r.ok, r.error
    assert r.path and os.path.exists(r.path)
    assert mc.verify_media(r.path)[0]
    assert any(e.get("state") == "downloading" for e in ev) or os.path.getsize(r.path) > 0


def test_real_audio_extract_mp3(http_server, tmp_path):
    spec = DownloadSpec(kind="audio", audio_format="mp3", bitrate="128", embed_thumbnail=False, embed_metadata=True)
    r = dl.run_download(f"{http_server}/clip.mp4", spec, str(tmp_path / "Song.%(ext)s"), dl.Control(), lambda e: None)
    assert r.ok, r.error
    assert r.path.endswith(".mp3") and mc.verify_media(r.path, expect_video=False)[0]


def test_real_wav_audio(http_server, tmp_path):
    spec = DownloadSpec(kind="audio", audio_format="flac", embed_thumbnail=False, embed_metadata=False)
    r = dl.run_download(f"{http_server}/tone.wav", spec, str(tmp_path / "Tone.%(ext)s"), dl.Control(), lambda e: None)
    assert r.ok, r.error
    assert r.path.endswith(".flac")


def test_real_404_maps_to_failure(http_server, tmp_path):
    r = dl.run_download(f"{http_server}/missing.mp4", DownloadSpec(kind="video", container="original", embed_thumbnail=False), str(tmp_path / "x.%(ext)s"), dl.Control(), lambda e: None)
    assert r.status == "failed" and r.error


def test_real_cancel_midway(http_server, tmp_path):
    c = dl.Control()
    c.cancel()
    r = dl.run_download(f"{http_server}/clip.mp4", DownloadSpec(kind="video", container="original", embed_thumbnail=False), str(tmp_path / "x.%(ext)s"), c, lambda e: None)
    assert r.status == "cancelled"


def test_real_pause_then_resume_from_part_file(media_dir, tmp_path):
    """Serve a throttled large file, pause part-way, resume, and confirm the resumed run uses a Range request."""
    import functools
    import http.server

    big = media_dir / "big.bin"
    big.write_bytes(os.urandom(3_000_000))
    ranges = []

    class Slow(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            path = self.translate_path(self.path)
            size = os.path.getsize(path)
            rng = self.headers.get("Range")
            start = 0
            if rng and rng.startswith("bytes="):
                start = int(rng[6:].split("-")[0])
                ranges.append(start)
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {start}-{size - 1}/{size}")
            else:
                self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(size - start))
            self.end_headers()
            with open(path, "rb") as fh:
                fh.seek(start)
                try:
                    while chunk := fh.read(50_000):
                        self.wfile.write(chunk)
                        time.sleep(0.03)
                except (BrokenPipeError, ConnectionResetError):
                    pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Slow, directory=str(media_dir)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/big.bin"
    spec = DownloadSpec(kind="video", container="original", embed_thumbnail=False, embed_metadata=False)
    out = str(tmp_path / "Big.%(ext)s")
    ctl = dl.Control()
    seen = {"bytes": 0}

    def on_prog(e):
        if e.get("state") == "downloading":
            seen["bytes"] = e["downloaded"]
            if e["downloaded"] > 600_000:
                ctl.pause()
    try:
        r1 = dl.run_download(url, spec, out, ctl, on_prog)
        assert r1.status == "paused", (r1.status, r1.error)
        parts = [f for f in os.listdir(tmp_path) if f.endswith(".part")]
        assert parts, "partial file should remain so the download can resume"
        part_size = os.path.getsize(tmp_path / parts[0])
        assert 0 < part_size < 3_000_000
        r2 = dl.run_download(url, spec, out, dl.Control(), lambda e: None)
        assert r2.ok, r2.error
        assert ranges and ranges[-1] > 0, "resume should have issued an HTTP Range request"
        assert os.path.getsize(r2.path) == 3_000_000
        assert open(r2.path, "rb").read() == big.read_bytes()
    finally:
        srv.shutdown()
