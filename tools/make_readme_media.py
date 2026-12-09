#!/usr/bin/env python3
"""Make the README media from the final trailer files: a size-capped landscape MP4, a vertical MP4, an animated preview
GIF and a poster frame from the end card. Needs ffmpeg and ffprobe on PATH; nothing else, no network.

  python tools/make_readme_media.py --landscape trailer-1080p.mp4 --vertical trailer-vertical.mp4 [--out assets/video]
                                    [--max-mb 25] [--poster-at SECONDS] [--gif-max-mb 8]

Outputs (names used by README.md): smbf-trailer-720p.mp4, smbf-trailer-vertical.mp4, smbf-trailer.gif, poster.png.
Each MP4 is re-encoded (H.264 + AAC, 60 fps, metadata stripped) with a rising CRF until it fits --max-mb. No file may exceed
50 MB, the hard limit of this repository. The pattern (GIF preview linking to the MP4, poster frame) follows the sibling AIBF.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

HARD_LIMIT_MB = 50


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("command failed: " + " ".join(str(c) for c in cmd[:3]) + "\n" + r.stderr[-800:])
    return r.stdout


def duration(path: Path) -> float:
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)])
    return float(json.loads(out)["format"]["duration"])


def mb(path: Path) -> float:
    return path.stat().st_size / 1_000_000


def encode(src: Path, dst: Path, width: int, height: int, max_mb: float):
    for crf in (24, 27, 30, 33, 36):
        run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vf", f"scale={width}:{height}:flags=lanczos,fps=60", "-c:v", "libx264",
             "-preset", "slow", "-crf", str(crf), "-pix_fmt", "yuv420p", "-profile:v", "high", "-movflags", "+faststart",
             "-c:a", "aac", "-b:a", "112k", "-map_metadata", "-1", "-fflags", "+bitexact", "-threads", "2", str(dst)])
        if mb(dst) <= max_mb:
            return crf
    raise SystemExit(f"{dst.name} is still {mb(dst):.1f} MB at CRF 36; cut the video or raise --max-mb (hard limit {HARD_LIMIT_MB} MB)")


def make_gif(src: Path, dst: Path, max_mb: float):
    for width, fps in ((480, 10), (420, 10), (400, 8), (320, 8), (280, 6)):
        flt = f"fps={fps},scale={width}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5"
        run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-an", "-filter_complex", flt, "-map_metadata", "-1", "-loop", "0", str(dst)])
        if mb(dst) <= max_mb:
            return width, fps
    raise SystemExit(f"{dst.name} is {mb(dst):.1f} MB even at the smallest setting; raise --gif-max-mb")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--landscape", required=True, type=Path)
    ap.add_argument("--vertical", required=True, type=Path)
    ap.add_argument("--out", type=Path, default=Path("assets/video"))
    ap.add_argument("--max-mb", type=float, default=25.0)
    ap.add_argument("--gif-max-mb", type=float, default=8.0)
    ap.add_argument("--poster-at", type=float, default=None, help="seconds into the landscape video; default: 1.2 s before the end (the end card)")
    a = ap.parse_args(argv)
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        print("ffmpeg and ffprobe are required (https://ffmpeg.org)", file=sys.stderr)
        return 2
    for p in (a.landscape, a.vertical):
        if not p.is_file():
            print(f"missing input: {p}", file=sys.stderr)
            return 2
    if a.max_mb > HARD_LIMIT_MB:
        print(f"--max-mb may not exceed {HARD_LIMIT_MB}", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    report = {}
    land, vert = a.out / "smbf-trailer-720p.mp4", a.out / "smbf-trailer-vertical.mp4"
    report[land.name] = {"crf": encode(a.landscape, land, 1280, 720, a.max_mb)}
    report[vert.name] = {"crf": encode(a.vertical, vert, 720, 1280, a.max_mb)}
    at = a.poster_at if a.poster_at is not None else max(0.0, duration(a.landscape) - 1.2)
    poster = a.out / "poster.png"
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{at:.2f}", "-i", str(a.landscape), "-frames:v", "1", "-vf", "scale=1280:720:flags=lanczos", "-map_metadata", "-1", str(poster)])
    gif = a.out / "smbf-trailer.gif"
    w, f = make_gif(a.landscape, gif, a.gif_max_mb)
    report[gif.name] = {"width": w, "fps": f}
    for p in (land, vert, gif, poster):
        report.setdefault(p.name, {})["mb"] = round(mb(p), 2)
        if mb(p) > HARD_LIMIT_MB:
            print(f"{p.name} is over {HARD_LIMIT_MB} MB", file=sys.stderr)
            return 1
    print(json.dumps({"poster_at_s": round(at, 2), **report}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
