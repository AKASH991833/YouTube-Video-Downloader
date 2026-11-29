"""Offline conversions with FFmpeg. Always argument lists, never a shell. Never overwrites originals."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field

from .filename_manager import unique_path

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

AUDIO_CODECS = {
    "mp3": ["-c:a", "libmp3lame"], "m4a": ["-c:a", "aac"], "aac": ["-c:a", "aac"], "wav": ["-c:a", "pcm_s16le"],
    "flac": ["-c:a", "flac"], "opus": ["-c:a", "libopus"], "ogg": ["-c:a", "libvorbis"],
}
VIDEO_EXTS = {"mp4", "mkv", "webm", "mov", "avi"}
AUDIO_EXTS = set(AUDIO_CODECS)


class ConversionError(Exception):
    pass


def find_tool(name: str, ffmpeg_dir: str | None = None) -> str | None:
    if ffmpeg_dir:
        for cand in (name + ".exe", name):
            p = os.path.join(ffmpeg_dir, cand)
            if os.path.isfile(p):
                return p
    return shutil.which(name)


def probe(path: str, ffmpeg_dir: str | None = None) -> dict:
    ffprobe = find_tool("ffprobe", ffmpeg_dir)
    if not ffprobe:
        raise ConversionError("ffprobe not found")
    r = subprocess.run([ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, creationflags=CREATE_NO_WINDOW)
    if r.returncode != 0:
        raise ConversionError(r.stderr.strip() or "ffprobe failed")
    data = json.loads(r.stdout or "{}")
    streams = data.get("streams", [])
    v = [s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")]
    a = [s for s in streams if s.get("codec_type") == "audio"]
    fmt = data.get("format", {})
    return {
        "duration": float(fmt["duration"]) if fmt.get("duration") else None,
        "size": int(fmt["size"]) if fmt.get("size") else None,
        "bitrate": int(fmt["bit_rate"]) if fmt.get("bit_rate") else None,
        "video_streams": v, "audio_streams": a,
        "has_video": bool(v), "has_audio": bool(a),
        "has_cover": any(s.get("disposition", {}).get("attached_pic") for s in streams if s.get("codec_type") == "video"),
        "width": v[0].get("width") if v else None, "height": v[0].get("height") if v else None,
        "tags": fmt.get("tags", {}),
    }


def verify_media(path: str, ffmpeg_dir: str | None = None, expect_video: bool | None = None) -> tuple[bool, str]:
    """Integrity check used after downloads: readable, has the expected streams, non-zero duration."""
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        return False, "file missing or empty"
    try:
        info = probe(path, ffmpeg_dir)
    except Exception as e:  # noqa: BLE001
        return False, str(e)[:200]
    if not info["has_audio"] and not info["has_video"]:
        return False, "no audio or video streams"
    if expect_video is True and not info["has_video"]:
        return False, "expected video stream missing"
    if expect_video is False and not info["has_audio"]:
        return False, "expected audio stream missing"
    if info["duration"] is not None and info["duration"] <= 0:
        return False, "zero duration"
    return True, "ok"


@dataclass
class ConvertOptions:
    target: str = "mp3"  # container/format by extension
    audio_bitrate: str | None = None  # "192"
    height: int | None = None  # scale video to this height (keeps aspect)
    crf: int | None = None  # video compression (lower = better, 18-30 typical)
    trim_start: str | None = None  # "00:00:10" or seconds
    trim_end: str | None = None
    volume_db: float | None = None  # +/- dB
    extract_audio: bool = False
    keep_metadata: bool = True
    keep_cover: bool = True
    out_dir: str | None = None
    extra: list[str] = field(default_factory=list)


_TIME = re.compile(r"^(\d+(\.\d+)?|(\d{1,2}:)?\d{1,2}:\d{1,2}(\.\d+)?)$")


def _validate_time(v: str | None):
    if v is not None and not _TIME.match(v):
        raise ConversionError(f"invalid time: {v!r}")


def build_command(ffmpeg: str, src: str, dst: str, o: ConvertOptions, src_info: dict | None = None) -> list[str]:
    tgt = o.target.lower().lstrip(".")
    if tgt not in VIDEO_EXTS | AUDIO_EXTS:
        raise ConversionError(f"unsupported target format: {tgt}")
    _validate_time(o.trim_start)
    _validate_time(o.trim_end)
    audio_out = tgt in AUDIO_EXTS or o.extract_audio
    cmd = [ffmpeg, "-hide_banner", "-nostdin", "-n"]  # -n: never overwrite
    if o.trim_start:
        cmd += ["-ss", o.trim_start]
    cmd += ["-i", src]
    if o.trim_end:
        cmd += ["-to", o.trim_end]
    if o.keep_metadata:
        cmd += ["-map_metadata", "0"]
    filters_a = []
    if o.volume_db:
        filters_a = ["-af", f"volume={float(o.volume_db)}dB"]
    if audio_out:
        want_cover = o.keep_cover and tgt in ("mp3", "m4a", "flac") and bool((src_info or {}).get("has_cover"))
        if want_cover:
            cmd += ["-map", "0:a:0", "-map", "0:v:0?", "-c:v", "copy", "-disposition:v", "attached_pic"]
            if tgt == "mp3":
                cmd += ["-id3v2_version", "3"]
        else:
            cmd += ["-vn", "-map", "0:a:0"]
        cmd += AUDIO_CODECS.get(tgt, AUDIO_CODECS["mp3"])
        if o.audio_bitrate and tgt in ("mp3", "m4a", "aac", "opus", "ogg"):
            if not o.audio_bitrate.isdigit():
                raise ConversionError("bitrate must be a number in kbps")
            cmd += ["-b:a", f"{int(o.audio_bitrate)}k"]
        cmd += filters_a
    else:
        vf = []
        if o.height:
            vf.append(f"scale=-2:{int(o.height)}")
        cmd += ["-map", "0:v:0", "-map", "0:a?"]
        if vf or o.crf is not None or tgt in ("webm", "avi"):
            vcodec = {"webm": "libvpx-vp9", "avi": "mpeg4", "mp4": "libx264", "mkv": "libx264", "mov": "libx264"}[tgt]
            cmd += ["-c:v", vcodec]
            if o.crf is not None:
                cmd += ["-crf", str(int(o.crf))] + (["-b:v", "0"] if vcodec == "libvpx-vp9" else [])
            if vf:
                cmd += ["-vf", ",".join(vf)]
            if vcodec == "libx264":
                cmd += ["-pix_fmt", "yuv420p", "-preset", "medium"]
        else:
            cmd += ["-c:v", "copy"]
        acodec = {"webm": "libopus", "avi": "libmp3lame"}.get(tgt, "aac")
        cmd += ["-c:a", acodec if (tgt in ("webm", "avi") or o.volume_db or o.audio_bitrate or tgt in ("mp4", "mov")) else "copy"]
        if o.audio_bitrate:
            cmd += ["-b:a", f"{int(o.audio_bitrate)}k"]
        cmd += filters_a
        if tgt in ("mp4", "mov"):
            cmd += ["-movflags", "+faststart"]
    cmd += o.extra
    cmd += [dst]
    return cmd


def convert(src: str, o: ConvertOptions, ffmpeg_dir: str | None = None, timeout: int = 3600) -> str:
    """Convert one file. Returns the output path. The original is never modified or deleted."""
    if not os.path.isfile(src):
        raise ConversionError("source file not found")
    ffmpeg = find_tool("ffmpeg", ffmpeg_dir)
    if not ffmpeg:
        raise ConversionError("ffmpeg not found. Open Diagnostics and use Repair.")
    info = probe(src, ffmpeg_dir)
    tgt = o.target.lower().lstrip(".")
    out_dir = o.out_dir or os.path.dirname(os.path.abspath(src))
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(src))[0]
    if os.path.splitext(src)[1].lstrip(".").lower() == tgt:
        stem += " (converted)"
    dst = unique_path(out_dir, stem, tgt)
    tmp = dst + ".tmp." + tgt
    cmd = build_command(ffmpeg, src, tmp, o, info)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, creationflags=CREATE_NO_WINDOW)
    if r.returncode != 0:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise ConversionError((r.stderr or "ffmpeg failed").strip().splitlines()[-1][:300])
    os.replace(tmp, dst)
    ok, why = verify_media(dst, ffmpeg_dir)
    if not ok:
        os.remove(dst)
        raise ConversionError(f"output failed verification: {why}")
    return dst


def convert_batch(files: list[str], o: ConvertOptions, ffmpeg_dir: str | None = None, on_item=None) -> list[tuple[str, str | None, str | None]]:
    out = []
    for f in files:
        try:
            res = convert(f, o, ffmpeg_dir)
            out.append((f, res, None))
        except Exception as e:  # noqa: BLE001
            out.append((f, None, str(e)))
        if on_item:
            on_item(out[-1])
    return out


def estimate_output(info: dict, o: ConvertOptions) -> dict:
    """Rough preview shown before converting. Clearly an estimate."""
    dur = info.get("duration") or 0
    if o.target in AUDIO_EXTS or o.extract_audio:
        kbps = int(o.audio_bitrate) if o.audio_bitrate and o.audio_bitrate.isdigit() else (1411 if o.target == "wav" else 128)
        return {"approx_bytes": int(dur * kbps * 125), "note": "estimate"}
    return {"approx_bytes": info.get("size"), "note": "estimate; depends on encoder settings"}
