"""Turn the formats a video really offers into choices, and build yt-dlp format strings.

Only qualities present in the extractor output are ever offered.
"""
from __future__ import annotations

from dataclasses import dataclass, field

VIDEO_CONTAINERS = ["mp4", "mkv", "webm", "mov", "avi", "original"]
AUDIO_FORMATS = ["mp3", "m4a", "aac", "wav", "flac", "opus", "ogg", "original"]
AUDIO_BITRATES = ["best", "vbr", "320", "256", "192", "160", "128", "96", "64"]
LOSSLESS_AUDIO = {"wav", "flac"}
LOSSY_AUDIO = {"mp3", "m4a", "aac", "opus", "ogg"}

# Which codecs each container can hold without re-encoding.
CONTAINER_VCODECS = {
    "mp4": {"avc1", "h264", "hevc", "h265", "av01", "av1"},
    "mkv": {"avc1", "h264", "hevc", "h265", "av01", "av1", "vp9", "vp09"},
    "webm": {"vp9", "vp09", "av01", "av1"},
    "mov": {"avc1", "h264", "hevc", "h265"},
}
CONTAINER_ACODECS = {
    "mp4": {"mp4a", "aac", "mp3", "opus", "ac-3"},
    "mkv": {"mp4a", "aac", "mp3", "opus", "vorbis", "flac", "ac-3"},
    "webm": {"opus", "vorbis"},
    "mov": {"mp4a", "aac"},
}

FALLBACK_POLICIES = ("ask", "next_lower", "best_available", "skip")

PRESETS = {
    "best_video": {"kind": "video", "height": None, "container": "mkv"},
    "8k": {"kind": "video", "height": 4320, "container": "mkv"},
    "4k": {"kind": "video", "height": 2160, "container": "mkv"},
    "full_hd": {"kind": "video", "height": 1080, "container": "mp4"},
    "mobile": {"kind": "video", "height": 720, "container": "mp4", "vcodec": "h264"},
    "small": {"kind": "video", "height": 480, "container": "mp4", "vcodec": "h264"},
    "best_audio": {"kind": "audio", "audio_format": "original", "bitrate": "best"},
    "dj_mp3": {"kind": "audio", "audio_format": "mp3", "bitrate": "320"},
    "lossless": {"kind": "audio", "audio_format": "flac", "bitrate": "best"},
    "original": {"kind": "video", "height": None, "container": "original"},
}


def short_codec(c: str | None) -> str:
    if not c or c == "none":
        return ""
    return c.split(".")[0].lower()


def codec_label(c: str | None) -> str:
    s = short_codec(c)
    return {"avc1": "H.264", "h264": "H.264", "hevc": "H.265", "hvc1": "H.265", "hev1": "H.265",
            "vp9": "VP9", "vp09": "VP9", "av01": "AV1", "av1": "AV1", "mp4a": "AAC", "opus": "Opus",
            "vorbis": "Vorbis", "flac": "FLAC"}.get(s, s.upper())


@dataclass
class QualityOption:
    height: int
    fps: int | None
    vcodecs: list[str]
    hdr: bool
    est_size: int | None
    label: str


@dataclass
class MediaOptions:
    qualities: list[QualityOption] = field(default_factory=list)
    audio: list[dict] = field(default_factory=list)  # {abr, codec, lang, size}
    subtitles: list[str] = field(default_factory=list)  # manual langs
    auto_subtitles: list[str] = field(default_factory=list)
    audio_langs: list[str] = field(default_factory=list)
    has_hdr: bool = False

    def heights(self) -> list[int]:
        return [q.height for q in self.qualities]


def _is_video(f: dict) -> bool:
    return f.get("vcodec") not in (None, "none") and (f.get("height") or 0) > 0


def _is_audio_only(f: dict) -> bool:
    return f.get("acodec") not in (None, "none") and f.get("vcodec") in (None, "none")


def _hdr(f: dict) -> bool:
    dr = (f.get("dynamic_range") or "SDR").upper()
    return dr != "SDR"


def _label(h: int) -> str:
    names = {144: "144p", 240: "240p", 360: "360p", 480: "480p", 720: "720p HD", 1080: "1080p Full HD",
             1440: "1440p QHD", 2160: "2160p 4K UHD", 4320: "4320p 8K UHD"}
    return names.get(h, f"{h}p")


def analyze_formats(info: dict) -> MediaOptions:
    """Build the list of genuinely available choices from a yt-dlp info dict."""
    opts = MediaOptions()
    groups: dict[tuple[int, int | None, bool], dict] = {}
    for f in info.get("formats") or []:
        if f.get("format_note") == "storyboard" or f.get("protocol") == "mhtml":
            continue
        if _is_video(f):
            fps = int(f["fps"]) if f.get("fps") else None
            key = (int(f["height"]), fps, _hdr(f))
            g = groups.setdefault(key, {"codecs": set(), "size": None})
            g["codecs"].add(short_codec(f.get("vcodec")))
            size = f.get("filesize") or f.get("filesize_approx")
            if size and (g["size"] is None or size > g["size"]):
                g["size"] = size
        elif _is_audio_only(f):
            opts.audio.append({
                "abr": f.get("abr"), "codec": short_codec(f.get("acodec")),
                "lang": f.get("language"), "size": f.get("filesize") or f.get("filesize_approx"),
            })
    for (h, fps, hdr), g in sorted(groups.items(), key=lambda kv: (-kv[0][0], -(kv[0][1] or 0), kv[0][2])):
        lbl = _label(h) + (f" {fps}fps" if fps and fps > 30 else "") + (" HDR" if hdr else "")
        opts.qualities.append(QualityOption(h, fps, sorted(g["codecs"]), hdr, g["size"], lbl))
    opts.has_hdr = any(q.hdr for q in opts.qualities)
    opts.subtitles = sorted((info.get("subtitles") or {}).keys())
    opts.auto_subtitles = sorted((info.get("automatic_captions") or {}).keys())
    opts.audio_langs = sorted({a["lang"] for a in opts.audio if a["lang"]})
    return opts


def resolve_height(requested: int | None, available: list[int], policy: str = "next_lower") -> tuple[int | None, str]:
    """Pick a height. Returns (height or None to skip/ask, reason).

    Never upscales: if the request exceeds the source we only ever return an available height.
    """
    if not available:
        return None, "no video formats available"
    avail = sorted(set(available), reverse=True)
    if requested is None:
        return avail[0], "best available"
    if requested in avail:
        return requested, "exact"
    if policy == "ask":
        return None, "ask"
    if policy == "skip":
        return None, "skip"
    if policy == "best_available":
        return avail[0], "best available (requested unavailable)"
    lower = [h for h in avail if h < requested]
    if lower:
        return lower[0], "next lower available"
    return avail[-1], "lowest available (requested lower than all)"


def container_compatible(container: str, vcodec: str, acodec: str = "") -> bool:
    c = container.lower()
    if c in ("original", "avi"):
        return True  # original keeps whatever the source is; avi is produced by conversion
    v_ok = not vcodec or short_codec(vcodec) in CONTAINER_VCODECS.get(c, set())
    a_ok = not acodec or short_codec(acodec) in CONTAINER_ACODECS.get(c, set())
    return v_ok and a_ok


def build_video_selector(height: int | None, fps: int | None = None, vcodec: str | None = None,
                         hdr: bool = False, container: str = "mp4") -> str:
    h = f"[height<={height}]" if height else ""
    f = f"[fps<={fps}]" if fps else ""
    vc = ""
    if vcodec:
        vc = {"h264": "[vcodec^=avc1]", "avc": "[vcodec^=avc1]", "h265": "[vcodec^=hev]|[vcodec^=hvc]",
              "hevc": "[vcodec^=hev]", "vp9": "[vcodec^=vp9]|[vcodec^=vp09]", "av1": "[vcodec^=av01]"}.get(vcodec.lower(), "")
        if "|" in vc:
            vc = vc.split("|")[0]
    dr = "[dynamic_range!=SDR]" if hdr else ""
    ext = ""
    if container == "mp4":
        # prefer streams that can be stream-copied into mp4
        ext = "[ext=mp4]"
    pref = f"bv*{h}{f}{vc}{dr}{ext}+ba[ext=m4a]/bv*{h}{f}{vc}{dr}+ba" if container == "mp4" else f"bv*{h}{f}{vc}{dr}+ba"
    fallback = f"/b{h}"
    return pref + fallback


@dataclass
class DownloadSpec:
    kind: str = "video"  # video | audio
    height: int | None = None
    fps: int | None = None
    vcodec: str | None = None
    hdr: bool = False
    container: str = "mp4"
    audio_format: str = "mp3"
    bitrate: str = "best"
    subtitles: list[str] = field(default_factory=list)
    sub_format: str = "srt"
    embed_subs: bool = False
    audio_langs: list[str] = field(default_factory=list)
    embed_thumbnail: bool = True
    save_thumbnail: bool = False
    embed_metadata: bool = True
    fallback_policy: str = "next_lower"

    @classmethod
    def from_preset(cls, name: str) -> "DownloadSpec":
        p = PRESETS[name]
        return cls(**{k: v for k, v in p.items()})


def audio_quality_note(source_abr: float | None, audio_format: str, bitrate: str) -> str | None:
    """Honest warning when conversion cannot add quality that the source never had."""
    if audio_format in LOSSLESS_AUDIO:
        return "Lossless formats (WAV/FLAC) keep the source audio exactly as it is. They do not restore quality YouTube already removed."
    if bitrate.isdigit() and source_abr and int(bitrate) > source_abr + 8:
        return (f"The source audio is about {int(source_abr)} kbps. Converting to {bitrate} kbps makes the file bigger "
                "but does not improve the sound.")
    return None


def build_ytdlp_options(spec: DownloadSpec, outtmpl: str, ffmpeg_dir: str | None = None,
                        speed_limit: int | None = None, fragments: int = 4, retries: int = 5,
                        archive: str | None = None) -> dict:
    """Options dict for yt_dlp.YoutubeDL. No shell strings anywhere."""
    o: dict = {
        "outtmpl": outtmpl, "noplaylist": True, "continuedl": True, "retries": retries,
        "fragment_retries": retries, "concurrent_fragment_downloads": fragments, "quiet": True,
        "no_warnings": True, "noprogress": True, "overwrites": False, "restrictfilenames": False,
        "windowsfilenames": True,
    }
    if ffmpeg_dir:
        o["ffmpeg_location"] = ffmpeg_dir
    if speed_limit:
        o["ratelimit"] = speed_limit
    if archive:
        o["download_archive"] = archive
    post: list[dict] = []
    if spec.kind == "audio":
        o["format"] = "bestaudio/best"
        if spec.audio_format != "original":
            pp = {"key": "FFmpegExtractAudio", "preferredcodec": spec.audio_format}
            if spec.bitrate.isdigit():
                pp["preferredquality"] = spec.bitrate
            elif spec.bitrate == "vbr":
                pp["preferredquality"] = "0"
            post.append(pp)
    else:
        o["format"] = build_video_selector(spec.height, spec.fps, spec.vcodec, spec.hdr, spec.container)
        if spec.container not in ("original", "avi"):
            o["merge_output_format"] = spec.container
        elif spec.container == "avi":
            post.append({"key": "FFmpegVideoConvertor", "preferedformat": "avi"})
    if spec.subtitles:
        o["writesubtitles"] = True
        o["writeautomaticsub"] = True
        o["subtitleslangs"] = spec.subtitles
        post.append({"key": "FFmpegSubtitlesConvertor", "format": spec.sub_format})
        if spec.embed_subs and spec.kind == "video" and spec.container in ("mkv", "mp4", "webm", "mov"):
            post.append({"key": "FFmpegEmbedSubtitle"})
    if spec.embed_metadata:
        post.append({"key": "FFmpegMetadata", "add_metadata": True})
    if spec.embed_thumbnail or spec.save_thumbnail:
        o["writethumbnail"] = True
        post.append({"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"})
        if spec.embed_thumbnail and not (spec.kind == "audio" and spec.audio_format in ("wav",)):
            post.append({"key": "EmbedThumbnail", "already_have_thumbnail": spec.save_thumbnail})
    if len(spec.audio_langs) > 1:
        o["format"] = o["format"].replace("+ba", "+mergeall[vcodec=none]") if spec.kind == "video" else o["format"]
        o["allow_multiple_audio_streams"] = True
    o["postprocessors"] = post
    return o
