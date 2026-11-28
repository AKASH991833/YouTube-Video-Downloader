import functools
import http.server
import os
import shutil
import subprocess
import threading

import pytest

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


@pytest.fixture(scope="session")
def media_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("media")
    ff = ["ffmpeg", "-v", "error", "-y"]
    subprocess.run(ff + ["-f", "lavfi", "-i", "testsrc=size=320x240:rate=15:duration=3", "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
                         "-c:v", "libx264", "-c:a", "aac", "-shortest", "-metadata", "title=Local Test", str(d / "clip.mp4")], check=True)
    subprocess.run(ff + ["-f", "lavfi", "-i", "sine=frequency=880:duration=2", str(d / "tone.wav")], check=True)
    subprocess.run(ff + ["-f", "lavfi", "-i", "color=c=red:s=300x300:d=1", "-frames:v", "1", str(d / "cover.jpg")], check=True)
    return d


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


@pytest.fixture(scope="session")
def http_server(media_dir):
    handler = functools.partial(QuietHandler, directory=str(media_dir))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture
def work(tmp_path):
    return tmp_path


def have(name):
    return shutil.which(name) is not None


__all__ = ["os"]
