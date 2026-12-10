#!/usr/bin/env python3
"""Draw the plugin icon (.claude-plugin/icon.png, 1024x1024): a stamp-red ring with a slash over "999" on a dark square.
Pillow only, no network. Usage: python tools/make_icon.py [--font path/to/bold.ttf] [--out .claude-plugin/icon.png]"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIZE = 1024
BG, RED, PAPER = (20, 22, 26), (214, 48, 49), (240, 236, 226)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--font", default="")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / ".claude-plugin" / "icon.png"))
    a = ap.parse_args()
    scale = 2  # draw at 2x and shrink for smooth edges
    img = Image.new("RGB", (SIZE * scale, SIZE * scale), BG)
    d = ImageDraw.Draw(img)
    s = SIZE * scale
    m = int(s * 0.10)
    d.ellipse((m, m, s - m, s - m), outline=RED, width=int(s * 0.06))
    d.line((m + int(s * 0.13), m + int(s * 0.13), s - m - int(s * 0.13), s - m - int(s * 0.13)), fill=RED, width=int(s * 0.06))
    size = int(s * 0.34)
    font = ImageFont.truetype(a.font, size) if a.font else ImageFont.load_default(size)
    box = d.textbbox((0, 0), "999", font=font)
    x, y = (s - (box[2] - box[0])) // 2 - box[0], (s - (box[3] - box[1])) // 2 - box[1]
    d.text((x, y), "999", font=font, fill=PAPER)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.resize((SIZE, SIZE), Image.LANCZOS).save(out, optimize=True)
    print(out, out.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
