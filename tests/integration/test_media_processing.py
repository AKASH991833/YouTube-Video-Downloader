import os
import shutil
import subprocess

import pytest

from app.core import media_converter as mc
from app.core import metadata_manager as mm
from app.core import thumbnail_manager as tm

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg missing")


def test_probe_video(media_dir):
    i = mc.probe(str(media_dir / "clip.mp4"))
    assert i["has_video"] and i["has_audio"] and i["height"] == 240 and 2.5 < i["duration"] < 3.5


@pytest.mark.parametrize("target", ["mp3", "m4a", "aac", "wav", "flac", "opus", "ogg"])
def test_video_to_audio_formats(media_dir, tmp_path, target):
    out = mc.convert(str(media_dir / "clip.mp4"), mc.ConvertOptions(target=target, out_dir=str(tmp_path)))
    ok, why = mc.verify_media(out, expect_video=False)
    assert ok, why
    assert not mc.probe(out)["has_video"]


@pytest.mark.parametrize("target", ["mkv", "mp4", "webm", "mov", "avi"])
def test_video_container_conversion(media_dir, tmp_path, target):
    out = mc.convert(str(media_dir / "clip.mp4"), mc.ConvertOptions(target=target, out_dir=str(tmp_path)))
    ok, why = mc.verify_media(out, expect_video=True)
    assert ok, why


def test_wav_to_mp3_bitrate(media_dir, tmp_path):
    out = mc.convert(str(media_dir / "tone.wav"), mc.ConvertOptions(target="mp3", audio_bitrate="64", out_dir=str(tmp_path)))
    br = mc.probe(out)["bitrate"]
    assert 50_000 < br < 90_000


def test_flac_to_mp3_chain(media_dir, tmp_path):
    flac = mc.convert(str(media_dir / "tone.wav"), mc.ConvertOptions(target="flac", out_dir=str(tmp_path)))
    mp3 = mc.convert(flac, mc.ConvertOptions(target="mp3", out_dir=str(tmp_path)))
    assert mc.verify_media(mp3)[0]


def test_resolution_scale_compress_trim_volume(media_dir, tmp_path):
    out = mc.convert(str(media_dir / "clip.mp4"), mc.ConvertOptions(target="mp4", height=120, crf=32, trim_start="0", trim_end="1.5", volume_db=-6, out_dir=str(tmp_path)))
    i = mc.probe(out)
    assert i["height"] == 120 and 1.0 < i["duration"] < 2.2


def test_original_never_modified_or_overwritten(media_dir, tmp_path):
    src = tmp_path / "in.mp4"
    shutil.copy(media_dir / "clip.mp4", src)
    before = src.read_bytes()
    o1 = mc.convert(str(src), mc.ConvertOptions(target="mp4"))  # same ext, same dir
    o2 = mc.convert(str(src), mc.ConvertOptions(target="mp4"))
    assert src.read_bytes() == before and o1 != str(src) and o1 != o2 and os.path.exists(o1) and os.path.exists(o2)


def test_batch(media_dir, tmp_path):
    files = [str(media_dir / "clip.mp4"), str(media_dir / "tone.wav"), str(tmp_path / "missing.mp4")]
    res = mc.convert_batch(files, mc.ConvertOptions(target="mp3", out_dir=str(tmp_path)))
    assert res[0][1] and res[1][1] and res[2][1] is None and "not found" in res[2][2]


def test_invalid_options_rejected(media_dir, tmp_path):
    with pytest.raises(mc.ConversionError):
        mc.convert(str(media_dir / "clip.mp4"), mc.ConvertOptions(target="exe", out_dir=str(tmp_path)))
    with pytest.raises(mc.ConversionError):
        mc.convert(str(media_dir / "clip.mp4"), mc.ConvertOptions(target="mp4", trim_start="1; rm -rf /", out_dir=str(tmp_path)))
    with pytest.raises(mc.ConversionError):
        mc.convert(str(media_dir / "clip.mp4"), mc.ConvertOptions(target="mp3", audio_bitrate="128 -f x", out_dir=str(tmp_path)))
    assert not list(tmp_path.glob("*.tmp.*"))


def test_corrupt_file_detected(tmp_path):
    bad = tmp_path / "bad.mp4"
    bad.write_bytes(b"this is not media" * 100)
    assert not mc.verify_media(str(bad))[0]
    empty = tmp_path / "empty.mp4"
    empty.write_bytes(b"")
    assert not mc.verify_media(str(empty))[0]
    assert not mc.verify_media(str(tmp_path / "nope.mp4"))[0]


def test_truncated_file_conversion_fails_cleanly(media_dir, tmp_path):
    data = (media_dir / "clip.mp4").read_bytes()
    t = tmp_path / "trunc.mp4"
    t.write_bytes(data[:200])
    with pytest.raises(mc.ConversionError):
        mc.convert(str(t), mc.ConvertOptions(target="mp3", out_dir=str(tmp_path)))
    assert not list(tmp_path.glob("*.mp3*"))


def test_mp3_tags_and_cover_art(media_dir, tmp_path):
    mp3 = mc.convert(str(media_dir / "tone.wav"), mc.ConvertOptions(target="mp3", out_dir=str(tmp_path)))
    tags = {"title": "Tera Naam", "artist": "Some Channel", "album": "Hindi Songs", "date": "2024", "comment": "https://youtu.be/x", "track": "3"}
    mm.write_tags_ffmpeg(mp3, tags, cover=str(media_dir / "cover.jpg"))
    assert mc.probe(mp3)["has_cover"]
    from mutagen.id3 import ID3
    id3 = ID3(mp3)
    assert id3.getall("APIC"), "ID3 APIC cover frame missing"
    assert id3.version[1] == 3  # ID3v2.3 for max compatibility
    assert str(id3["TIT2"]) == "Tera Naam" and str(id3["TALB"]) == "Hindi Songs"
    assert mm.read_tags(mp3)["artist"] == ["Some Channel"]
    assert mc.verify_media(mp3)[0]


def test_hindi_tags_roundtrip(media_dir, tmp_path):
    m4a = mc.convert(str(media_dir / "tone.wav"), mc.ConvertOptions(target="m4a", out_dir=str(tmp_path)))
    mm.write_tags_ffmpeg(m4a, {"title": "तुम हो", "artist": "कलाकार"}, cover=str(media_dir / "cover.jpg"))
    assert mc.probe(m4a)["has_cover"]
    assert mc.probe(m4a)["tags"].get("title") == "तुम हो"


def test_cover_preserved_through_conversion(media_dir, tmp_path):
    mp3 = mc.convert(str(media_dir / "tone.wav"), mc.ConvertOptions(target="mp3", out_dir=str(tmp_path / "a")))
    mm.write_tags_ffmpeg(mp3, {"title": "X"}, cover=str(media_dir / "cover.jpg"))
    m4a = mc.convert(mp3, mc.ConvertOptions(target="m4a", out_dir=str(tmp_path / "b")))
    assert mc.probe(m4a)["has_cover"] and mc.probe(m4a)["tags"].get("title") == "X"


def test_thumbnail_pick_and_webp_to_jpeg(media_dir, tmp_path):
    info = {"thumbnails": [{"url": "https://i.ytimg.com/vi/x/default.jpg", "width": 120, "height": 90},
                           {"url": "https://i.ytimg.com/vi/x/maxresdefault.webp", "width": 1280, "height": 720},
                           {"url": "https://i.ytimg.com/vi/x/hq.jpg", "width": 480, "height": 360}]}
    assert tm.best_thumbnail(info).endswith("maxresdefault.webp")
    assert tm.best_thumbnail({"thumbnail": "u"}) == "u" and tm.best_thumbnail({}) is None
    webp = tmp_path / "t.webp"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(media_dir / "cover.jpg"), str(webp)], capture_output=True)
    if r.returncode != 0:
        pytest.skip("ffmpeg lacks webp encoder")
    jpg = tm.to_jpeg(str(webp), str(tmp_path / "t.jpg"))
    assert os.path.getsize(jpg) > 100


def test_thumbnail_host_allowlist():
    assert tm.is_allowed_thumbnail_url("https://i.ytimg.com/vi/x/hq.jpg")
    assert not tm.is_allowed_thumbnail_url("http://i.ytimg.com/x.jpg")
    assert not tm.is_allowed_thumbnail_url("https://evil.example/x.jpg")
    assert not tm.is_allowed_thumbnail_url("https://ytimg.com.evil.example/x.jpg")
    with pytest.raises(ValueError):
        tm.download_thumbnail("https://evil.example/x.jpg", "/tmp/x")
