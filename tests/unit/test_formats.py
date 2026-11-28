from app.core import format_selector as fs

INFO = {"formats": [
    {"format_id": "18", "height": 360, "fps": 30, "vcodec": "avc1.42001E", "acodec": "mp4a.40.2", "filesize": 10_000_000},
    {"format_id": "137", "height": 1080, "fps": 30, "vcodec": "avc1.640028", "acodec": "none", "filesize": 80_000_000},
    {"format_id": "248", "height": 1080, "fps": 30, "vcodec": "vp9", "acodec": "none", "filesize": 60_000_000},
    {"format_id": "299", "height": 1080, "fps": 60, "vcodec": "avc1.64002a", "acodec": "none"},
    {"format_id": "313", "height": 2160, "fps": 30, "vcodec": "vp9.2", "acodec": "none", "dynamic_range": "HDR10"},
    {"format_id": "140", "acodec": "mp4a.40.2", "vcodec": "none", "abr": 129.5, "language": "en"},
    {"format_id": "251", "acodec": "opus", "vcodec": "none", "abr": 130, "language": "hi"},
    {"format_id": "sb0", "format_note": "storyboard", "height": 90, "vcodec": "none"},
], "subtitles": {"en": [{}]}, "automatic_captions": {"hi": [{}], "en": [{}]}}


def test_only_real_qualities_listed():
    o = fs.analyze_formats(INFO)
    assert o.heights() == [2160, 1080, 1080, 360]
    assert 4320 not in o.heights() and 1440 not in o.heights()
    assert o.has_hdr
    labels = [q.label for q in o.qualities]
    assert "2160p 4K UHD HDR" in labels and "1080p Full HD 60fps" in labels


def test_codecs_and_sizes_collected():
    o = fs.analyze_formats(INFO)
    q1080 = [q for q in o.qualities if q.height == 1080 and q.fps == 30][0]
    assert set(q1080.vcodecs) == {"avc1", "vp9"} and q1080.est_size == 80_000_000


def test_audio_subs_langs():
    o = fs.analyze_formats(INFO)
    assert len(o.audio) == 2 and o.audio_langs == ["en", "hi"]
    assert o.subtitles == ["en"] and o.auto_subtitles == ["en", "hi"]


def test_storyboards_ignored():
    assert all(q.height != 90 for q in fs.analyze_formats(INFO).qualities)


def test_resolve_height_policies():
    av = [1080, 720, 360]
    assert fs.resolve_height(720, av) == (720, "exact")
    assert fs.resolve_height(2160, av, "next_lower")[0] == 1080
    assert fs.resolve_height(2160, av, "best_available")[0] == 1080
    assert fs.resolve_height(2160, av, "skip")[0] is None
    assert fs.resolve_height(2160, av, "ask") == (None, "ask")
    assert fs.resolve_height(480, av, "next_lower")[0] == 360
    assert fs.resolve_height(144, av, "next_lower")[0] == 360  # lowest, never invents 144p
    assert fs.resolve_height(None, av)[0] == 1080
    assert fs.resolve_height(1080, [])[0] is None


def test_never_upscales():
    for req in (2160, 4320, 99999):
        h, _ = fs.resolve_height(req, [360, 480])
        assert h in (360, 480)


def test_container_compatibility():
    assert fs.container_compatible("mp4", "avc1", "mp4a")
    assert not fs.container_compatible("mp4", "vp9", "mp4a")
    assert fs.container_compatible("mkv", "vp9", "opus")
    assert fs.container_compatible("webm", "vp09", "opus")
    assert not fs.container_compatible("webm", "avc1", "opus")
    assert fs.container_compatible("original", "anything")


def test_video_selector_string():
    s = fs.build_video_selector(1080, fps=60, container="mkv")
    assert "height<=1080" in s and "fps<=60" in s and "bv*" in s
    assert "ext=mp4" in fs.build_video_selector(720, container="mp4")


def test_ytdlp_options_audio_mp3_320():
    o = fs.build_ytdlp_options(fs.DownloadSpec(kind="audio", audio_format="mp3", bitrate="320"), "/x/%(title)s.%(ext)s")
    pp = {p["key"]: p for p in o["postprocessors"]}
    assert pp["FFmpegExtractAudio"]["preferredcodec"] == "mp3" and pp["FFmpegExtractAudio"]["preferredquality"] == "320"
    assert "EmbedThumbnail" in pp and "FFmpegMetadata" in pp
    assert o["noplaylist"] is True and o["overwrites"] is False


def test_ytdlp_options_video_mkv_merge_and_subs():
    o = fs.build_ytdlp_options(fs.DownloadSpec(kind="video", height=2160, container="mkv", subtitles=["en"], embed_subs=True), "o", speed_limit=500_000, fragments=8)
    assert o["merge_output_format"] == "mkv" and o["ratelimit"] == 500_000 and o["concurrent_fragment_downloads"] == 8
    assert o["subtitleslangs"] == ["en"]
    assert any(p["key"] == "FFmpegEmbedSubtitle" for p in o["postprocessors"])


def test_options_are_data_not_shell():
    o = fs.build_ytdlp_options(fs.DownloadSpec(), "x")
    assert isinstance(o, dict) and "shell" not in o


def test_audio_quality_honesty():
    assert "does not improve" in fs.audio_quality_note(128, "mp3", "320")
    assert "do not restore" in fs.audio_quality_note(128, "flac", "best")
    assert fs.audio_quality_note(256, "mp3", "192") is None


def test_presets_valid():
    for name in fs.PRESETS:
        fs.DownloadSpec.from_preset(name)
    assert fs.PRESETS["4k"]["height"] == 2160 and fs.PRESETS["8k"]["height"] == 4320
    assert fs.PRESETS["dj_mp3"]["bitrate"] == "320"
