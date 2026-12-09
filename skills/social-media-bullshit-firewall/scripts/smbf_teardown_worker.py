"""smbf_teardown_worker - runs inside the teardown venv (needs Pillow); prints one JSON line.

  smbf_teardown_worker.py fingerprint <teardown-dir>

A 64-bit difference hash (dHash) of the first and last frame of every shot, read from the frames that rea-video
already cut out (breakdown.json assets). Used for repeated shots inside a video and for comparing two videos
offline (recycled or copied footage candidates). Nothing is sent anywhere.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def dhash(path) -> str:
    from PIL import Image
    with Image.open(path) as im:
        g = im.convert("L").resize((9, 8), Image.LANCZOS)
        px = list(g.getdata())
    bits = 0
    for y in range(8):
        for x in range(8):
            bits = (bits << 1) | (1 if px[y * 9 + x] > px[y * 9 + x + 1] else 0)
    return f"{bits:016x}"


def fingerprint(outdir) -> dict:
    out = Path(outdir)
    b = json.loads((out / "breakdown.json").read_text(encoding="utf-8"))
    frames = []
    for s in b.get("shots") or []:
        a = s.get("assets") or {}
        for which, key, t in (("first", "first_frame", s.get("start")), ("last", "last_frame", s.get("end"))):
            rel = a.get(key)
            p = out / rel if rel else None
            if p and p.is_file():
                try:
                    frames.append({"shot": int(s.get("index") or 0), "which": which, "t": round(float(t or 0.0), 2), "hash": dhash(p)})
                except Exception:
                    continue
    return {"algo": "dhash64", "frames": frames}


def main(argv) -> int:
    if len(argv) == 3 and argv[1] == "fingerprint":
        print(json.dumps(fingerprint(argv[2])))
        return 0
    print("usage: smbf_teardown_worker.py fingerprint <teardown-dir>", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
