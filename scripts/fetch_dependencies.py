"""Download FFmpeg + Deno for Windows from their official release pages, verify SHA-256, extract to dependencies/.

Run by CI and by developers: python scripts/fetch_dependencies.py
Nothing is executed. Every archive is checked against the checksum file published next to it, and the
resulting file hashes are written to dependencies/manifest.json so the installed app can re-verify them.
"""
from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "dependencies"
FFMPEG_BASE = "https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/latest/"
FFMPEG_ZIP = "ffmpeg-n8.1-latest-win64-gpl-8.1.zip"
DENO_VERSION = "v2.9.8"
DENO_BASE = f"https://github.com/denoland/deno/releases/download/{DENO_VERSION}/"
DENO_ZIP = "deno-x86_64-pc-windows-msvc.zip"
ALLOWED = ("https://github.com/",)


def fetch(url: str, limit: int = 400_000_000) -> bytes:
    if not url.startswith(ALLOWED):
        raise SystemExit(f"refusing to download from {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "ytdp-build"})
    with urllib.request.urlopen(req, timeout=120) as r:  # noqa: S310
        data = r.read(limit + 1)
    if len(data) > limit:
        raise SystemExit("download too large")
    return data


def parse_checksum_line(text: str, filename: str) -> str | None:
    """Handles 'hash  name' (sha256sum) and PowerShell Get-FileHash blocks ('Hash : ...')."""
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[-1].lstrip("*") == filename and len(parts[0]) == 64:
            return parts[0].lower()
    for line in text.splitlines():
        if line.strip().lower().startswith("hash"):
            return line.split(":", 1)[1].strip().lower()
    return None


def verified(url: str, sums_url: str, name: str) -> bytes:
    data = fetch(url)
    want = parse_checksum_line(fetch(sums_url).decode("utf-8", "replace"), name)
    got = hashlib.sha256(data).hexdigest()
    if not want or want != got:
        raise SystemExit(f"CHECKSUM MISMATCH for {name}: expected {want}, got {got}")
    print(f"verified {name} {got}")
    return data


def extract(data: bytes, wanted: set[str], dest: Path, tmp: Path) -> None:
    tmp.write_bytes(data)
    with zipfile.ZipFile(tmp) as z:
        for info in z.infolist():
            base = Path(info.filename).name
            if base in wanted and not info.is_dir():
                (dest / base).write_bytes(z.read(info))
    tmp.unlink()


def main() -> int:
    DEST.mkdir(exist_ok=True)
    ff = verified(FFMPEG_BASE + FFMPEG_ZIP, FFMPEG_BASE + "checksums.sha256", FFMPEG_ZIP)
    extract(ff, {"ffmpeg.exe", "ffprobe.exe"}, DEST, DEST / "_ff.zip")
    dn = verified(DENO_BASE + DENO_ZIP, DENO_BASE + DENO_ZIP + ".sha256sum", DENO_ZIP)
    extract(dn, {"deno.exe"}, DEST, DEST / "_dn.zip")
    files = {}
    for n in ("ffmpeg.exe", "ffprobe.exe", "deno.exe"):
        p = DEST / n
        if not p.exists():
            raise SystemExit(f"{n} missing after extraction")
        files[n] = hashlib.sha256(p.read_bytes()).hexdigest()
    (DEST / "manifest.json").write_text(json.dumps({"files": files, "ffmpeg": FFMPEG_ZIP, "deno": DENO_VERSION}, indent=2), encoding="utf-8")
    print("dependencies ready:", ", ".join(files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
