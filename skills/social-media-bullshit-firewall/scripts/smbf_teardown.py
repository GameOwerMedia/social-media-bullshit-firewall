"""smbf_teardown - shot-by-shot video teardown as evidence (rea-video, vendored, offline by default).

A post's video is taken apart shot by shot: cuts, timeline, transitions, text on screen, sound and structure.
The result goes into the SMBF report as evidence with a confidence, never as a verdict. It sits next to the
signals of smbf_media (exiftool, c2patool, ffmpeg, rapidocr, faster-whisper).

The engine is rea-video by JuneYaooo (Apache-2.0), pinned at the audited commit 70a0d5e and VENDORED in
vendor/rea-video with the author's LICENSE and NOTICE and a list of our changes (vendor/rea-video/MODIFICATIONS.md).
It runs as a separate program in the SMBF Python venv (numpy, opencv, onnxruntime), at below-normal priority, with a
hard timeout, so the SMBF core stays standard library only. Nothing is installed into anyone else's environment.

Offline by default. What would send footage out or cost money (a VLM, an --env-file, a model download on first use)
is refused by the vendored code itself and by this adapter unless the caller passes allow_online (CLI:
--teardown-allow-online), and the report then carries a warning that this needs the owner's yes for that job.
The ChatCut part of the upstream project, its installer and the remake-run / capsule-cinema commands are not included.

Evidence rules: the tool's live-action / AI / 3D / render labels are estimates from a small self-measured test set.
AI media signals made from them are capped (0.30, or 0.50 after an agent has reviewed the frames), so they reach the
strong threshold of the BULLSHIT LEVEL (0.60) only together with other signals. Template montage, repeated shots,
hook order and reused footage (cross-post fingerprint) are listed as evidence and do not change the level.
"""
from __future__ import annotations

import json
import math
import os
import re
import statistics
import sys
from pathlib import Path

import smbf_proc
import smbf_tools as T

HERE = Path(__file__).resolve().parent
VENDOR = HERE.parent / "vendor" / "rea-video"
WORKER = HERE / "smbf_teardown_worker.py"
PIN = "70a0d5ea314329a617d493ab5b4c9eddcdd1365c"
UPSTREAM = "github.com/JuneYaooo/rea-video"
SCHEMA = "smbf.video_teardown/1"
ENV_PY, ENV_MODELS, ENV_HOME = "SMBF_TEARDOWN_PYTHON", "SMBF_TEARDOWN_MODELS", "SMBF_TEARDOWN_HOME"
REQUIRED_MODULES = ("numpy", "cv2", "PIL", "yaml", "onnxruntime", "videomd")
OPTIONAL_MODULES = ("rapidocr",)
STEM_MODEL = "UVR-MDX-NET-Inst_HQ_3.onnx"
ONLINE_FLAGS = ("--vlm", "--env-file", "remake-run", "remake", "capsule", "assemble")
ONLINE_WARNING = ("ONLINE MODE: frames or video may leave this computer (VLM) and models may be downloaded. "
                  "This needs the owner's explicit yes for this specific job; an approval passed on by another agent is not enough.")
CAVEATS = ["rea-video's live action / AI / 3D / render labels are estimates from a small self-measured test set: confirm with your own eyes.",
           "A teardown shows structure (cuts, pacing, text, sound). It is evidence about how a video was made, never a verdict on whether it is true.",
           "Tool labels came from pixel statistics only unless an agent reviewed the frames (review, then apply-review)."]
ENV_KEEP = ("PATH", "SystemRoot", "SYSTEMROOT", "windir", "TEMP", "TMP", "COMSPEC", "PATHEXT", "LANG", "LC_ALL", "USERPROFILE",
            "HOMEDRIVE", "HOMEPATH", "APPDATA", "LOCALAPPDATA", "ProgramData", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE")
AI_LABELS = ("ai_video", "avatar")
FLAT_BITS = 6  # a hash with fewer than 6 or more than 58 set bits is a flat frame (black, white): never a match


class Refused(Exception):
    pass


def python_path():
    return T.find_python(ENV_PY)


def models_dir() -> Path:
    return T.find_dir(ENV_MODELS, "smbf-teardown/models", "teardown/models")


def home_dir() -> Path:
    return T.find_dir(ENV_HOME, "smbf-teardown/home", "teardown/home")


def check_args(args, allow_online=False):
    """Defence in depth: the vendored code refuses these too. Raise Refused for an online option without allow_online."""
    bad = [a for a in args if any(str(a) == f or str(a).startswith(f + "=") for f in ONLINE_FLAGS)]
    if bad and not allow_online:
        raise Refused(f"{', '.join(bad)} would send footage out or cost money: needs --teardown-allow-online and the owner's yes for this job")
    return True


def build_env(allow_online=False, base=None) -> dict:
    """A whitelisted environment: no API keys, no .env, no proxies of the caller. Never a copy of the real environment."""
    src = os.environ if base is None else base
    env = {k: src[k] for k in ENV_KEEP if k in src}
    env.update({"PYTHONUTF8": "1", "PYTHONPATH": str(VENDOR), "REA_VIDEO_HOME": str(home_dir()),
                "REA_VIDEO_MODELS": str(models_dir()), "OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2"})
    if allow_online:
        env["SMBF_TEARDOWN_ALLOW_ONLINE"] = "1"
    return env


def availability(run=smbf_proc.run) -> dict:
    """Is the teardown module usable here? Never raises; a missing piece gives status SKIPPED with the reason."""
    out = {"vendor": (VENDOR / "rea_video" / "cli.py").is_file(), "python": None, "modules": {}, "models": {},
           "ffmpeg": None, "status": "SKIPPED", "reason": None}
    if not out["vendor"]:
        out["reason"] = "vendored rea-video not found (vendor/rea-video)"
        return out
    py = python_path()
    if not py:
        out["reason"] = f"no Python venv for the teardown: set {ENV_PY} to a python with numpy, opencv-python-headless, onnxruntime, Pillow, PyYAML, videomd (see requirements-teardown.txt)"
        return out
    out["python"] = py
    mods = list(REQUIRED_MODULES + OPTIONAL_MODULES)
    code = "import importlib.util as u,json;print(json.dumps({m:u.find_spec(m) is not None for m in %r}))" % (mods,)
    rc, so, _ = run([py, "-c", code], 60)
    try:
        out["modules"] = json.loads((so or "").strip().splitlines()[-1])
    except (ValueError, IndexError):
        out["reason"] = "the teardown Python did not start"
        return out
    missing = [m for m in REQUIRED_MODULES if not out["modules"].get(m)]
    if missing:
        out["reason"] = "missing Python packages in the teardown venv: " + ", ".join(missing)
        return out
    md = models_dir()
    out["models"] = {STEM_MODEL: (md / STEM_MODEL).is_file(), "face_detection_yunet_2023mar.onnx": (md / "face_detection_yunet_2023mar.onnx").is_file()}
    import smbf_media as ME
    out["ffmpeg"] = ME.find_tool("ffmpeg")
    if not out["ffmpeg"]:
        out["reason"] = "ffmpeg not found (set SMBF_FFMPEG or put it on PATH)"
        return out
    out["status"] = "OK"
    return out


def command(py, video, outdir, lang="en", stems=True, vlm=False, allow_online=False) -> list:
    cmd = [py, "-m", "rea_video", "decompose", str(video), "-o", str(outdir), "--lang", "en" if lang not in ("en", "zh") else lang,
           "--no-asr", "--no-speakers"]
    if not stems:
        cmd.append("--no-stems")
    if vlm:
        cmd.append("--vlm")
    else:
        cmd.append("--no-vlm")
    check_args(cmd[3:], allow_online)
    return cmd


def skipped(reason, status="SKIPPED") -> dict:
    return {"schema": SCHEMA, "status": status, "note": reason, "online": False, "tool": tool_info(), "caveats": list(CAVEATS), "signals": []}


def tool_info() -> dict:
    return {"name": "rea-video", "upstream": UPSTREAM, "commit": PIN[:7], "license": "Apache-2.0", "vendored": True}


def teardown(video, outdir, *, lang="en", allow_online=False, vlm=False, timeout=1800, run=smbf_proc.run, transcript=None) -> dict:
    """Take one local video apart. Returns the video_teardown object of the SMBF report (status OK, SKIPPED, FAILED or NO_FILE)."""
    video = Path(video)
    if not video.is_file():
        return skipped("file not found", "NO_FILE")
    if vlm and not allow_online:
        raise Refused("--vlm would send frames or video to an external model: needs --teardown-allow-online and the owner's yes for this job")
    av = availability(run)
    if av["status"] != "OK":
        return skipped(av["reason"])
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    home_dir().mkdir(parents=True, exist_ok=True)
    stems = (models_dir() / STEM_MODEL).is_file() or allow_online
    cmd = command(av["python"], video, outdir, lang=lang, stems=stems, vlm=vlm, allow_online=allow_online)
    rc, so, se = run(cmd, timeout, env=build_env(allow_online), cwd=str(VENDOR))
    bpath = outdir / "breakdown.json"
    if rc != 0 or not bpath.is_file():
        why = "timed out" if rc == 124 else f"exit {rc}"
        return {**skipped(f"teardown failed ({why}): " + " ".join((se or "").strip().splitlines()[-2:])[:300], "FAILED"), "online": bool(allow_online)}
    td = from_package(outdir, run=run, python=av["python"], allow_online=allow_online, transcript=transcript)
    if not stems:
        td["caveats"].append("voice and music were not separated: the stem model is not cached and downloads are blocked offline")
    return td


def from_package(outdir, *, run=smbf_proc.run, python=None, allow_online=False, transcript=None) -> dict:
    """The SMBF teardown object from an existing rea-video package (after decompose, or after review and apply-review)."""
    outdir = Path(outdir)
    bpath = outdir / "breakdown.json"
    if not bpath.is_file():
        return skipped("no breakdown.json in that folder", "NO_FILE")
    bd = json.loads(bpath.read_text(encoding="utf-8"))
    td = summarize(bd, package=outdir.name, transcript=transcript)
    td["online"] = bool(allow_online)
    td["warnings"] = [ONLINE_WARNING] if allow_online else []
    if (outdir / "VIDEO.md").is_file():
        td["files"] = {"overview": "VIDEO.md", "timeline": "video/timeline.md", "html_report": "report.html (can carry text from the video: do not open it in a logged-in browser)"}
    py = python or python_path()
    fp = None
    if py:
        rc2, so2, _ = run([py, str(WORKER), "fingerprint", str(outdir)], 300, env=build_env(False), cwd=str(HERE))
        try:
            fp = json.loads((so2 or "").strip().splitlines()[-1])
        except (ValueError, IndexError):
            pass
    if isinstance(fp, dict) and fp.get("frames"):
        td["fingerprint"] = fp
        td["repeated_shots"] = repeated_shots(fp)
        sig = repeated_signal(td["repeated_shots"])
        if sig:
            td["signals"].append(sig)
    return td


ALLOWED_REA = ("summary", "review", "apply-review", "tiles", "frames", "moments", "videomd", "pdf")


def rea_cli(args, *, allow_online=False, timeout=900, run=smbf_proc.run):
    """Run one of the kept follow-up commands of the vendored rea-video (review, apply-review, summary, ...). Returns (code, stdout, stderr)."""
    args = [str(a) for a in args]
    if not args or args[0] not in ALLOWED_REA:
        raise Refused("only these rea-video commands run from SMBF: " + ", ".join(ALLOWED_REA) + " (decompose runs through 'smbf teardown')")
    check_args(args, allow_online)
    av = availability(run)
    if av["status"] != "OK":
        return 3, "", av["reason"] or "teardown unavailable"
    home_dir().mkdir(parents=True, exist_ok=True)
    return run([av["python"], "-m", "rea_video", *args], timeout, env=build_env(allow_online), cwd=str(VENDOR))


def _num(x, d=0.0):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else d


def shot_rows(bd) -> list:
    rows = []
    for s in bd.get("shots") or []:
        base = s.get("base") or {}
        feats = s.get("features") or {}
        rows.append({"n": int(s.get("index") or len(rows) + 1), "start": round(_num(s.get("start")), 2), "end": round(_num(s.get("end")), 2),
                     "duration": round(_num(s.get("duration")), 2), "made": base.get("label"), "made_text": base.get("label_zh") or base.get("label"),
                     "confidence": round(_num(base.get("confidence")), 2), "decided_by": base.get("decided_by"),
                     "camera": feats.get("camera"), "transition": s.get("transition_in"),
                     "overlay": sorted({str(x.get("kind")) for x in (s.get("layers") or []) if isinstance(x, dict) and x.get("kind")})})
    return rows


def shot_stats(rows) -> dict:
    d = [r["duration"] for r in rows if r["duration"] > 0]
    if not d:
        return {"count": len(rows)}
    mean = statistics.fmean(d)
    cv = (statistics.pstdev(d) / mean) if mean else 0.0
    return {"count": len(rows), "avg_s": round(mean, 2), "median_s": round(statistics.median(d), 2), "min_s": round(min(d), 2),
            "max_s": round(max(d), 2), "cv": round(cv, 2)}


HOOKS = [
    ("WAIT_TILL_END", re.compile(r"(wait (till|until|for) (the )?end|stay (till|until) the end|watch (till|until) the end|till the end|do ko\u0144ca|zosta\u0144 do ko\u0144ca|nie wychod\u017a)", re.I), 0.40),
    ("CURIOSITY_GAP", re.compile(r"(you won'?t believe|nobody (tells|talks)|they don'?t want you to know|what happens next|shocking|doctors hate|this changes everything|nie uwierzysz|tego ci nie powiedz\u0105)", re.I), 0.35),
    ("URGENCY", re.compile(r"(act now|limited time|last chance|before it'?s deleted|share before|zanim usun\u0105)", re.I), 0.30),
    ("PART_2_BAIT", re.compile(r"(\bpart (2|two|ii)\b|cz\u0119\u015b\u0107 2)", re.I), 0.20),
    ("CTA_FOLLOW", re.compile(r"(\bfollow( for more| me)?\b|\bsubscribe\b|link in (my )?bio|comment below|turn on notifications|smash (the )?like|\bobserwuj\b|zasubskrybuj|link w bio|udost\u0119pnij)", re.I), 0.20),
]


def find_hooks(bd, duration) -> list:
    hits, last = [], {}
    for c in ((bd.get("packaging") or {}).get("text_cues") or []):
        txt = str(c.get("text") or "")
        t0 = _num(c.get("t0"))
        for kind, rx, _w in HOOKS:
            key = (kind, txt.lower())
            if rx.search(txt) and not (key in last and t0 - last[key] < 3.0):
                last[key] = t0
                where = "first 3 s" if t0 <= 3.0 else "last 20%" if duration and t0 >= 0.8 * duration else "middle"
                hits.append({"kind": kind, "t": round(t0, 1), "text": txt[:80], "where": where})
    hits.sort(key=lambda h: h["t"])
    return hits[:40]


def hook_signals(hooks, transcript=None) -> list:
    sigs = []
    first = [h for h in hooks if h["where"] == "first 3 s" and h["kind"] != "CTA_FOLLOW"]
    last_cta = [h for h in hooks if h["where"] == "last 20%" and h["kind"] == "CTA_FOLLOW"]
    if first:
        conf = max(w for k, _, w in HOOKS if k in {h["kind"] for h in first})
        sigs.append({"signal": "engagement hook in the first 3 s: " + ", ".join(sorted({h["kind"] for h in first})), "kind": "HOOK_ORDER",
                     "confidence": round(conf, 2), "evidence": [f'{h["t"]}s "{h["text"]}"' for h in first[:4]],
                     "note": "ordinary creators use hooks too; counts only together with other signals"})
    if first and last_cta:
        sigs.append({"signal": "hook first, call to action last (engagement-bait structure)", "kind": "HOOK_ORDER", "confidence": 0.30,
                     "evidence": [f'{h["t"]}s "{h["text"]}"' for h in (first[:2] + last_cta[:2])], "note": "a common structure of content farms and of ordinary creators alike"})
    return sigs


def template_signal(rows, stats, bd) -> dict | None:
    if len(rows) < 8:
        return None
    parts, ev = 0.0, []
    if stats.get("cv", 9) <= 0.30:
        parts += 0.15
        ev.append(f"uniform shot lengths (CV {stats['cv']}, mean {stats['avg_s']} s)")
    au = bd.get("audio") or {}
    on, chance = _num(au.get("cuts_on_beat_ratio")), _num(au.get("cuts_on_beat_chance"))
    if au.get("beat_synced_edit") or (on and on >= chance + 0.25):
        parts += 0.15
        ev.append(f"cuts land on the beat ({on:.0%} vs {chance:.0%} by chance)")
    sub = sum(1 for r in rows if "subtitle" in r["overlay"])
    if sub >= 0.7 * len(rows):
        parts += 0.10
        ev.append(f"captions on {sub} of {len(rows)} shots")
    kinds = [r["transition"] for r in rows[1:] if r["transition"] and r["transition"] != "cut"]
    if kinds:
        top = max(set(kinds), key=kinds.count)
        if kinds.count(top) >= 0.6 * len(rows[1:]):
            parts += 0.10
            ev.append(f"the same transition ({top}) on most cuts")
    if parts < 0.25:
        return None
    return {"signal": "template-like montage (content-farm pattern)", "kind": "TEMPLATE_MONTAGE", "confidence": round(min(0.5, parts), 2), "evidence": ev,
            "note": "editing apps and templates produce the same pattern for honest creators; evidence only"}


def ai_signals_from(rows, bd) -> list:
    sigs = []
    aigc = (bd.get("provenance") or {}).get("aigc")
    if aigc:
        sigs.append({"signal": "container metadata carries an AIGC (AI-generated content) label", "kind": "AI_MEDIA", "modality": "media", "tool": "rea-video",
                     "confidence": 0.80, "evidence": [f"provenance.aigc: {str(aigc)[:120]}"],
                     "note": "a declared label, not a measurement; metadata can be stripped or forged"})
    total = sum(r["duration"] for r in rows) or 0.0
    ai = sum(r["duration"] for r in rows if r["made"] in AI_LABELS)
    share = (ai / total) if total else 0.0
    reviewed = any(r["decided_by"] and r["decided_by"] != "deterministic" for r in rows)
    cap = 0.50 if reviewed else 0.30
    if share >= 0.30:
        conf = round(cap * min(1.0, share / 0.8), 2)
        sigs.append({"signal": f"{share:.0%} of the runtime looks like AI video (estimate)", "kind": "AI_MEDIA", "modality": "media", "tool": "rea-video",
                     "confidence": conf, "evidence": [f"{ai:.1f} of {total:.1f} s labelled AI video or AI avatar",
                                                      "labels from " + ("pixel statistics reviewed by an agent" if reviewed else "pixel statistics only (no image review)")],
                     "note": f"capped at {cap:.2f}: the tool's labels come from a small self-measured test set"})
    ss = bd.get("sound_sources") or {}
    mus = ss.get("music") or {}
    p = _num((mus.get("probs") or {}).get("ai_generated"))
    if mus.get("leaning") == "ai_generated" and p >= 0.5:
        sigs.append({"signal": "the soundtrack leans towards AI-generated music (estimate)", "kind": "AI_MEDIA", "modality": "media", "tool": "rea-video",
                     "confidence": round(min(0.25, p * 0.4), 2), "evidence": [f"p(ai_generated) {p:.2f} from the waveform and the music-video prior"],
                     "note": "AI music is not evidence of a deceptive post; weak on purpose"})
    return sigs


def summarize(bd, package="teardown", transcript=None) -> dict:
    """Turn a rea-video breakdown.json into the video_teardown object of the SMBF report."""
    src = bd.get("source") or {}
    rows = shot_rows(bd)
    stats = shot_stats(rows)
    dur = _num(src.get("duration")) or (rows[-1]["end"] if rows else 0.0)
    summ = bd.get("summary") or {}
    pk = bd.get("packaging") or {}
    au = bd.get("audio") or {}
    ss = bd.get("sound_sources") or {}
    hooks = find_hooks(bd, dur)
    td = {
        "schema": SCHEMA, "status": "OK", "online": False, "warnings": [], "tool": {**tool_info(), "version": (bd.get("tool") or {}).get("version")},
        "package": package, "file": src.get("filename") or src.get("path"),
        "source": {"duration_s": src.get("duration"), "width": src.get("width"), "height": src.get("height"), "fps": src.get("fps"),
                   "aspect": src.get("aspect_ratio"), "sha256_head": src.get("sha256_head"), "has_audio": src.get("has_audio")},
        "shots": stats, "cuts": [r["start"] for r in rows[1:]][:200], "timeline": rows[:80],
        "made_mix": [{"label": m.get("label"), "text": m.get("label_zh"), "seconds": m.get("seconds"), "ratio": m.get("ratio")} for m in (summ.get("production_mix") or [])],
        "transitions": summ.get("transitions") or {}, "overlay_kinds": summ.get("overlay_kinds") or [],
        "text": {"counts": (pk.get("counts") or {}).get("text") or {}, "cues": len(pk.get("text_cues") or []), "stickers": (pk.get("counts") or {}).get("stickers", 0)},
        "audio": {"has_audio": au.get("has_audio"), "tempo_bpm": au.get("tempo_bpm"), "voice": (au.get("voice") or {}).get("style") if (au.get("voice") or {}).get("present") else None,
                  "music_source_leaning": (ss.get("music") or {}).get("leaning"), "cuts_on_beat_ratio": au.get("cuts_on_beat_ratio"),
                  "beat_synced_edit": au.get("beat_synced_edit"), "sfx_events": len((au.get("sfx") or {}).get("events") or [])},
        "tool_verdict": str(summ.get("verdict") or "")[:300], "tool_confidence": summ.get("confidence"),
        "hooks": hooks, "hook_order": " -> ".join(f'{h["kind"]}@{h["t"]}s' for h in hooks[:12]) or None,
        "repeated_shots": [], "signals": [], "caveats": list(CAVEATS),
    }
    td["signals"] += ai_signals_from(rows, bd)
    t = template_signal(rows, stats, bd)
    if t:
        td["signals"].append(t)
    td["signals"] += hook_signals(hooks, transcript)
    return td


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def _informative(h: str) -> bool:
    n = bin(int(h, 16)).count("1")
    return FLAT_BITS <= n <= 64 - FLAT_BITS


def repeated_shots(fp, max_dist=5) -> list:
    """Shots whose first frames look the same: a loop or reused footage inside one video."""
    firsts = [f for f in fp.get("frames") or [] if f.get("which") == "first" and _informative(f["hash"])]
    out = []
    for i, a in enumerate(firsts):
        for b in firsts[i + 2:]:
            d = hamming(a["hash"], b["hash"])
            if d <= max_dist:
                out.append({"shots": [a["shot"], b["shot"]], "t": [a.get("t"), b.get("t")], "distance": d})
    return out[:30]


def repeated_signal(rep) -> dict | None:
    if not rep:
        return None
    return {"signal": f"{len(rep)} repeated shot pair(s) inside the video (loop or reused footage)", "kind": "REPEATED_SHOTS",
            "confidence": round(min(0.45, 0.25 + 0.05 * len(rep)), 2),
            "evidence": [f"shots {r['shots'][0]} and {r['shots'][1]} look alike (dHash distance {r['distance']})" for r in rep[:4]],
            "note": "visual similarity of first frames; montage and loops are normal editing, so this is a lead only"}


def compare_fingerprints(fa, fb, max_dist=6) -> dict:
    """How much of video A's keyframes also appear in video B (perceptual hash, offline)."""
    a = [f for f in (fa or {}).get("frames") or [] if _informative(f["hash"])]
    b = [f for f in (fb or {}).get("frames") or [] if _informative(f["hash"])]
    if not a or not b:
        return {"matched": 0, "total": len(a), "share": 0.0}
    matched = [(f, min(b, key=lambda g: hamming(f["hash"], g["hash"]))) for f in a]
    ok = [(f, g) for f, g in matched if hamming(f["hash"], g["hash"]) <= max_dist]
    return {"matched": len(ok), "total": len(a), "share": round(len(ok) / len(a), 2),
            "pairs": [{"a_shot": f["shot"], "a_t": f.get("t"), "b_shot": g["shot"], "b_t": g.get("t")} for f, g in ok[:12]]}


def reuse_signal(cmp, other_name="the other video") -> dict | None:
    if cmp["matched"] < 3 or cmp["share"] < 0.25:
        return None
    return {"signal": f"keyframes match {other_name} ({cmp['matched']} of {cmp['total']}): recycled or copied footage candidate", "kind": "REUSED_FOOTAGE",
            "confidence": round(min(0.85, 0.40 + 0.5 * cmp["share"]), 2),
            "evidence": [f"{cmp['matched']} of {cmp['total']} keyframes within perceptual-hash distance 6", "pairs: " + ", ".join(f"shot {p['a_shot']}~{p['b_shot']}" for p in cmp.get("pairs", [])[:6])],
            "note": "visually similar frames are not proof of copying: find out which upload is older and who made it before saying so"}


def load_fingerprint(path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(d, dict) and d.get("frames"):
        return d
    vt = (d.get("video_teardown") if isinstance(d, dict) else None) or d
    fp = vt.get("fingerprint") if isinstance(vt, dict) else None
    if not fp or not fp.get("frames"):
        raise ValueError("no fingerprint in that file")
    return fp


def ai_media_signals(td) -> list:
    """The teardown signals that belong to the report's AI media part (same shape as smbf_media signals)."""
    out = []
    for s in (td or {}).get("signals") or []:
        if s.get("kind") == "AI_MEDIA":
            out.append({k: s[k] for k in ("signal", "modality", "confidence", "evidence", "tool", "note") if k in s})
    return out


def all_signals(td) -> list:
    return list((td or {}).get("signals") or [])
