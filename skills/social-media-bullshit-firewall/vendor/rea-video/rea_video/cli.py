# SMBF NOTICE (Apache-2.0 section 4b): modified from rea-video 70a0d5e by the SMBF authors on 2026-12-09: removed the capsule-cinema, remake, plan, drive, eval, models, prefs, memory and correct commands; --vlm and --env-file are gated by _offline. See ../MODIFICATIONS.md.
"""rea-video command line."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

from .util import ASR_LANGS, LOG, OCR_LANGS, load_env_files, read_json, setup_logging, read_image, write_json
from .i18n import LANGS, T, U, set_lang, set_ui_lang
from .classify import LABELS
from .vlm import vlm_note



def _vlm_wanted(args) -> bool:
    """SMBF: --vlm (or prefs vlm=on) sends frames or video to an external model, so it is blocked unless online is allowed."""
    from ._offline import require_online_cli
    from .memory import pref

    wanted = bool(getattr(args, "vlm", False)) or (pref("vlm") == "on" and not getattr(args, "no_vlm", False))
    if wanted:
        require_online_cli("--vlm (frames or video would be sent to an external model)")
    return wanted


def _env(args) -> None:
    from ._offline import allowed, require_online_cli
    from .memory import pref

    if not allowed():
        if getattr(args, "env_file", None) or pref("env_file"):
            require_online_cli("--env-file (a VLM configuration)")
        return  # SMBF: offline module, no .env is read

    # 不读当前目录的 .env：在别人的仓库里运行时，它可以改 VLM 地址或 CAPSULE_CINEMA_PYTHON
    files = [Path(__file__).resolve().parent.parent / ".env"]
    explicit = getattr(args, "env_file", None)
    env_file = explicit or pref("env_file")
    if env_file:
        if not Path(env_file).expanduser().is_file():
            # silently skipping it made people think the VLM was configured
            msg = U("找不到配置文件 {p}", "env file not found: {p}", p=env_file)
            if explicit:
                raise SystemExit(f"rea-video: {msg}")
            LOG.warning("%s%s", msg, U("（来自 prefs env_file）", " (from prefs env_file)"))
        files.insert(0, Path(env_file).expanduser())
    loaded = load_env_files(files)
    if loaded:
        LOG.debug("env loaded from %s", loaded)


def _ocr_lang(args) -> None:
    """--ocr-lang (or prefs ocr_lang) -> $REA_OCR_LANG, which overlay.get_ocr reads."""
    from .memory import pref

    lang = getattr(args, "ocr_lang", None) or pref("ocr_lang")
    if lang:
        if lang not in OCR_LANGS:
            raise SystemExit(U(f"错误：不支持的 OCR 语言 {lang}（可选：{', '.join(OCR_LANGS)}）", f"error: unsupported OCR language {lang} (choose from: {', '.join(OCR_LANGS)})"))
        os.environ["REA_OCR_LANG"] = lang


def _asr_lang(args) -> None:
    """--asr-lang (or prefs asr_lang) -> $REA_ASR_LANG, which speech.transcribe reads."""
    from .memory import pref

    lang = getattr(args, "asr_lang", None) or pref("asr_lang")
    if lang:
        if lang not in ASR_LANGS:
            raise SystemExit(U(f"错误：不支持的语音识别语言 {lang}（可选：{', '.join(ASR_LANGS)}）", f"error: unsupported speech language {lang} (choose from: {', '.join(ASR_LANGS)})"))
        os.environ["REA_ASR_LANG"] = lang


def _check_vlm_config() -> None:
    """Fail fast on a misconfigured VLM: a typo in REA_VLM_MEDIA must not silently run text-only."""
    from .vlm import VLMConfig

    try:
        VLMConfig.from_env()
    except ValueError as exc:
        raise SystemExit(f"rea-video: {exc}")


def _vlm_client(out: Path):
    from .vlm import make_client

    client = make_client(out / "vlm_cache")
    if client is None:
        raise SystemExit(U("rea-video: --vlm 需要 GEMINI_API_KEY，或 REA_VLM_BASE_URL / REA_VLM_API_KEY / REA_VLM_MODEL",
                           "rea-video: --vlm needs GEMINI_API_KEY, or REA_VLM_BASE_URL / REA_VLM_API_KEY / REA_VLM_MODEL"))
    return client


def cmd_decompose(args) -> int:
    from .pipeline import decompose

    _ocr_lang(args)
    _asr_lang(args)

    out = Path(args.out) if args.out else Path("out") / Path(args.video).stem
    from .memory import pref

    meta = None
    if args.meta:
        s_meta = args.meta.strip()
        try:
            meta = json.loads(s_meta) if s_meta.startswith("{") else read_json(Path(s_meta))
        except (ValueError, OSError) as exc:
            raise SystemExit(U(f"rea-video: --meta 解析失败：{exc}", f"rea-video: invalid --meta: {exc}"))
    use_vlm = _vlm_wanted(args)
    if use_vlm:
        _check_vlm_config()
    stems = not args.no_stems and pref("stems", "on") == "on"
    lang = args.lang or pref("lang", "zh")
    if lang not in LANGS:
        raise SystemExit(U(f"错误：不支持的报告语言 {lang}（可选：{', '.join(LANGS)}）", f"error: unsupported report language {lang} (choose from: {', '.join(LANGS)})"))
    b = decompose(args.video, out, use_vlm=use_vlm, whole_vlm=not args.no_whole, ocr=not args.no_ocr,
                  workers=args.workers, engine=args.engine or pref("engine"), platform_meta=meta, stems=stems,
                  packaging=not args.no_packaging, lang=lang, asr=not args.no_asr, max_shots_vlm=max(1, args.max_vlm_shots),
                  speakers=not args.no_speakers, survey=not args.no_survey, moments=not args.no_moments)
    print(json.dumps({"out": str(out), "verdict": b["summary"]["verdict"], "shots": b["summary"]["shots"],
                      "confidence": b["summary"]["confidence"], "vlm": b["summary"]["vlm"],
                      "report": str(out / "report.html")}, ensure_ascii=False, indent=2))
    return 0


def cmd_survey(args) -> int:
    from .media import video_info
    from .memory import pref
    from .shots import build_track, detect_shots
    from .survey import run, vlm_asker

    out = Path(args.out) if args.out else Path("out") / Path(args.video).stem
    info = video_info(args.video)
    track = build_track(str(args.video), info)
    asker = None
    if _vlm_wanted(args):
        _check_vlm_config()
        from .vlm import prompt_lang_note

        asker = vlm_asker(_vlm_client(out), prompt_lang_note())
    res = run(Path(args.video).expanduser().resolve(), out.expanduser().resolve(), track, detect_shots(track), info,
              asker=asker, workers=args.workers, detail=not args.no_detail)
    if res["status"] == "waiting":
        res["next"] = U("看 images 里的图，按 tasks 里的问题把答案写进 waiting 里的文件（各文件互不相关，可以并发），再运行同一条命令",
                        "look at the images, answer the questions in tasks into the waiting files (independent: can run in parallel), then run the same command again")
    else:
        res["next"] = U("运行 rea-video decompose（同一个 -o），镜头按这次的切点切分，关键帧和节奏写进报告",
                        "run rea-video decompose (same -o): shots follow these cuts, key frames and rhythm go into the report")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


def cmd_moments(args) -> int:
    """Special moments, coarse to fine: the stretches from the words and an overview, then the key frames of each."""
    import shutil

    from . import moments as mo
    from .memory import pref
    from .pipeline import finalize

    out = Path(args.out_dir)
    b = read_json(out / "breakdown.json")
    set_lang(b.get("lang", "zh"))
    if args.redo and (out / "moments").is_dir():
        shutil.rmtree(out / "moments")
        b.get("moments", {}).pop("items", None)
        if "moments" in b:
            b["moments"]["status"] = "pending"
    m = b.setdefault("moments", {})
    track = None
    if ("hints" not in m or "measured" not in m) and Path(b["source"]["path"]).is_file():
        from .media import video_info
        from .shots import build_track

        track = build_track(b["source"]["path"], video_info(b["source"]["path"]))
    if "hints" not in m:
        voc = out / "stems" / "vocals.wav"
        m.update(genre=mo.genre(b), status="pending",
                 hints=mo.hints((b.get("speech") or {}).get("lines") or [], voc if voc.is_file() else None, track, b["source"]["duration"]))
    if "measured" not in m and track is not None:  # a breakdown from before the frame measurements
        fps = float(b["source"].get("fps") or track.fps or 30.0)
        skips = [(int(round(s["transition"]["start"] * fps)), int(round(s["transition"]["end"] * fps)))
                 for s in (b.get("shots") or [])[1:] if s.get("transition")]
        m["measured"] = mo.measured(track, [s["start_frame"] for s in (b.get("shots") or [])[1:]], skip=skips)
    asker = None
    if _vlm_wanted(args):
        _check_vlm_config()
        from .vlm import prompt_lang_note

        asker = mo.vlm_asker(_vlm_client(out), prompt_lang_note())
    res = mo.run(b, out, asker=asker)
    if res["status"] == "waiting":
        res["next"] = T("看 images 里的图，按 tasks 里的说明把答案写进 waiting 里的文件（filled 改成 true），再运行同一条命令",
                        "look at the images, answer as the task says into the waiting file (set filled to true), then run the same command again")
        write_json(out / "breakdown.json", b, compact=True)
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 0
    finalize(b, out)
    from .moments import summary_line

    print(summary_line(b) or T("没有找到特殊时刻", "No special moments found"))
    for it in b["moments"].get("items") or []:
        f = it.get("files") or {}
        print(f"  {it['id']}: " + " ".join(f[k] for k in ("strip", "slow", "reveal", "clip") if f.get(k)))
    print(T("报告「特殊时刻」一节和 video/moments.md 已更新", "The report's “Special moments” section and video/moments.md are updated"))
    return 0


def cmd_review(args) -> int:
    """Write review_tasks.json + review_answers.json so a multimodal agent can act as the VLM."""
    from .review import build_tasks

    out = Path(args.out_dir)
    b = read_json(out / "breakdown.json")
    set_lang(b.get("lang", "zh"))
    tasks, answers = build_tasks(b, str(out))
    from .util import dumps_rows

    (out / "review_tasks.json").write_text(dumps_rows(tasks), encoding="utf-8")
    ans_path = out / "review_answers.json"
    if args.force or not ans_path.is_file():
        ans_path.write_text(dumps_rows(answers), encoding="utf-8")
    high = [s for s in tasks["shots"] if s["priority"] == "high"]
    print(U(f"{len(tasks['shots'])} 个镜头待看图复核，其中 {len(high)} 个优先：", f"{len(tasks['shots'])} shots to review by eye, {len(high)} first: ") + ", ".join(f"{s['id']}({'; '.join(s['why'])})" for s in high))
    print(U("说明和图片路径：", "Instructions and image paths: ") + str(out / 'review_tasks.json'))
    print(U("把答案填进：", "Write answers to: ") + str(ans_path))
    print(U(f"然后运行：rea-video apply-review {out} --by <你的名字>", f"Then run: rea-video apply-review {out} --by <your name>"))
    return 0


def cmd_apply_review(args) -> int:
    from .pipeline import finalize
    from .review import apply_answers

    out = Path(args.out_dir)
    b = read_json(out / "breakdown.json")
    if args.lang:
        b["lang"] = args.lang
    set_lang(b.get("lang", "zh"))
    answers = read_json(Path(args.answers) if args.answers else out / "review_answers.json")
    from .memory import pref

    log = apply_answers(b, answers, by=args.by or pref("reviewer"))
    b = finalize(b, out)
    for p in log["problems"]:
        print(U(f"跳过 {p}", f"skipped {p}"))
    if log.get("unanswered"):
        print(U(f"没作答、已跳过 {len(log['unanswered'])} 个镜头", f"skipped {len(log['unanswered'])} unanswered shots"))
    changed = [(r["id"], log["before"][r["id"]], r["base"]["label"]) for r in b["shots"]
               if r["id"] in log["before"] and log["before"][r["id"]] != r["base"]["label"]]
    print(U(f"已并入 {len(log['applied'])}/{len(b['shots'])} 个镜头；改判 {len(changed)} 个", f"merged {len(log['applied'])}/{len(b['shots'])} shots, {len(changed)} changed") +
          (U("：", ": ") + ", ".join(f"{i} {a}→{c}" for i, a, c in changed) if changed else ""))
    print(U("结论: ", "Verdict: ") + b['summary']['verdict'])
    print(f"VLM: {b['summary']['vlm']}")
    if log.get("packaging"):
        print(U("已并入包装复核：", "Merged packaging review: ") + ", ".join(f"{k} {n}" for k, n in log["packaging"].items()))
    if not log["applied"] and not log.get("packaging") and not log["problems"]:
        print(U("答案文件里没有可并入的镜头（先按 review_tasks.json 填 review_answers.json）", "no shots to merge in the answers file (fill review_answers.json following review_tasks.json first)"))
    return 0 if log["applied"] or log.get("packaging") else 1


def cmd_stems(args) -> int:
    from .stems import extract_stems

    out = Path(args.out) if args.out else Path("out") / Path(args.video).stem
    print(json.dumps(extract_stems(args.video, out), ensure_ascii=False, indent=2))
    return 0


def cmd_probe(args) -> int:
    from .media import require_tools, video_info
    from .probe import provenance

    require_tools(("ffprobe",))
    info = video_info(args.video)
    p = provenance(info)
    p.pop("tags", None) if not args.tags else None
    print(json.dumps({"width": info.width, "height": info.height, "fps": info.fps, "duration": info.duration,
                      "vcodec": info.vcodec, "aspect_ratio": info.aspect_ratio, "provenance": p}, ensure_ascii=False, indent=2))
    return 0


def cmd_videomd(args) -> int:
    from .videomd import write

    root = Path(args.out_dir)
    if args.check:
        from .videomd import check

        errs = check(root)
        print("\n".join(errs) if errs else T("符合 VIDEO.md 规范", "conforms to the VIDEO.md spec"))
        return 1 if errs else 0
    b = read_json(root / "breakdown.json")
    set_lang(b.get("lang", "zh"))
    print(write(b, root))
    return 0


def cmd_clean_paths(args) -> int:
    from .clean_paths import clean_paths

    rows = clean_paths(Path(args.dir), apply=args.apply)
    changed = [r for r in rows if r["cleaned"]]
    kept = [r for r in rows if r["kept"]]
    for r in changed:
        print(f"{'cleaned' if args.apply else 'would clean'} {r['package']}: {', '.join(r['cleaned'])}")
    for r in kept:
        print(f"still has local paths {r['package']}: {', '.join(r['kept'])}")
    for r in rows:
        if r["error"]:
            print(f"failed {r['package']}: {r['error']}", file=sys.stderr)
    print(T("{n} 个包，{c} 个{v}，{k} 个仍含运行时要用的本机路径（分享前别带上这些文件）",
            "{n} packages, {c} {v}, {k} still hold local paths a later step needs (leave those files out when sharing)",
            n=len(rows), c=len(changed), v=T("已清理", "cleaned") if args.apply else T("待清理（加 --apply 执行）", "to clean (add --apply)"), k=len(kept)))
    return 1 if any(r["error"] for r in rows) else 0


def cmd_pdf(args) -> int:
    from .pdf import write_pdf

    try:
        print(write_pdf(Path(args.out_dir)))
    except RuntimeError as e:
        print(f"rea-video: {e}", file=sys.stderr)
        return 1
    return 0


def cmd_tiles(args) -> int:
    """Time-labelled frame grid for close inspection of a passage."""
    import cv2
    import numpy as np

    from .media import extract_frame, video_info
    from .visual import shot_sheet

    # bad numbers used to die deep inside numpy / PIL with a traceback, or silently print an empty result
    if args.every <= 0:
        raise SystemExit(U("rea-video: --every 必须大于 0（两次抽帧的间隔秒数）", "rea-video: --every must be greater than 0 (seconds between frames)"))
    if Path(args.video).is_dir() and (Path(args.video) / "breakdown.json").is_file():
        pkg_dir = Path(args.video)
        sp = Path(read_json(pkg_dir / "breakdown.json")["source"]["path"])
        args.video = str(pkg_dir / sp if not sp.is_absolute() and (pkg_dir / sp).is_file() else sp)  # a package: its source video
    if args.start < 0:
        raise SystemExit(U("rea-video: --start 不能小于 0", "rea-video: --start cannot be negative"))
    if args.cols < 1:
        raise SystemExit(U("rea-video: --cols 至少为 1", "rea-video: --cols must be at least 1"))
    if args.max < 1:
        raise SystemExit(U("rea-video: --max 至少为 1", "rea-video: --max must be at least 1"))
    if args.cell < 1:
        raise SystemExit(U("rea-video: --cell 至少为 1", "rea-video: --cell must be at least 1"))
    info = video_info(args.video)
    end = args.end if args.end is not None else info.duration
    if args.start >= end:
        raise SystemExit(U(f"rea-video: --end 必须大于 --start（视频时长 {info.duration:.2f} 秒）", f"rea-video: --end must be after --start (video is {info.duration:.2f} s)"))
    times = list(np.arange(args.start, end, args.every))[: args.max]
    import tempfile

    focus_box = None
    if getattr(args, "focus", None):
        try:
            vals = [float(v) for v in str(args.focus).replace("，", ",").split(",")]
        except ValueError:
            vals = []
        if len(vals) != 4 or not (0.0 <= vals[0] < vals[2] <= 1.0 and 0.0 <= vals[1] < vals[3] <= 1.0):
            raise SystemExit(U("rea-video: --focus 必须是 0–1 之间的 x0,y0,x1,y1（且 x0<x1, y0<y1）",
                               "rea-video: --focus must be x0,y0,x1,y1 in 0..1 with x0<x1 and y0<y1"))
        focus_box = vals
    frames, kept_times = [], []
    with tempfile.TemporaryDirectory() as tmpd:
        for i, t in enumerate(times):
            if focus_box:  # a region of the frame, enlarged to the cell width (x0,y0,x1,y1 in 0-1)
                x0, y0, x1, y1 = focus_box
                p = extract_frame(args.video, float(t), Path(tmpd) / f"tile_{i:03d}.jpg")
                img = read_image(p)
                if img is not None:
                    h, w = img.shape[:2]
                    img = img[int(y0 * h):max(int(y0 * h) + 2, int(y1 * h)), int(x0 * w):max(int(x0 * w) + 2, int(x1 * w))]
                    img = cv2.resize(img, (args.cell, max(2, int(args.cell * img.shape[0] / max(1, img.shape[1])))), interpolation=cv2.INTER_CUBIC)
            else:
                p = extract_frame(args.video, float(t), Path(tmpd) / f"tile_{i:03d}.jpg", width=args.cell)
                img = read_image(p)
            if img is not None:
                if getattr(args, "grid", False):  # tenths of the whole frame, for placing a point (x, y in 0-1, top left 0,0)
                    h, w = img.shape[:2]
                    for k in range(1, 10):
                        x, y = int(w * k / 10), int(h * k / 10)
                        cv2.line(img, (x, 0), (x, h), (0, 255, 255), 1)
                        cv2.line(img, (0, y), (w, y), (0, 255, 255), 1)
                        cv2.putText(img, f".{k}", (x + 2, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 255, 255), 1)
                        cv2.putText(img, f".{k}", (2, y - 2), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 255, 255), 1)
                frames.append(img)
                kept_times.append(float(t))
    rows = [frames[i:i + args.cols] for i in range(0, len(frames), args.cols)]
    paths = []
    for r, row in enumerate(rows):
        out = Path(args.out) if len(rows) == 1 else Path(args.out).with_name(f"{Path(args.out).stem}_{r + 1}{Path(args.out).suffix}")
        shot_sheet(row, kept_times[r * args.cols:(r + 1) * args.cols], out, n=len(row), cell_w=args.cell)
        paths.append(str(out))
    print(json.dumps({"tiles": paths, "times": [round(float(t), 3) for t in kept_times]}, ensure_ascii=False))
    return 0


def cmd_frames(args) -> int:
    from .layers import scene_frames

    if args.every <= 0:
        raise SystemExit(U("rea-video: --every 必须大于 0", "rea-video: --every must be greater than 0"))
    out = Path(args.out_dir)
    if not (out / "breakdown.json").is_file():
        raise SystemExit(U(f"rea-video: {out} 下没有 breakdown.json，先运行 decompose", f"rea-video: no breakdown.json in {out}, run decompose first"))
    res = scene_frames(out, every=args.every, n_points=args.points, all_shots=args.all)
    if not res["scenes"]:
        print(T("没有代码渲染镜头（加 --all 对所有镜头取帧）", "no code-rendered shots (add --all to cover every shot)"))
        return 0
    print(json.dumps({"scenes": len(res["scenes"]), "file": str(out / "frames" / "scenes.json"),
                      "cuts": [s["start"] for s in res["scenes"]]}, ensure_ascii=False))
    return 0


def cmd_summary(args) -> int:
    """Compact, agent-friendly view of a breakdown (instead of reading the whole JSON)."""
    from .i18n import T, join

    b = read_json(Path(args.breakdown))
    set_lang(b.get("lang", "zh"))
    s = b["summary"]
    lines = [f"{b['source']['filename']} | {b['source']['duration']}s {b['source']['width']}x{b['source']['height']} {b['source']['fps']}fps",
             f"{T('结论', 'Verdict')}: {s['verdict']}", f"{T('置信度', 'Confidence')}: {s['confidence']}", f"VLM: {s.get('vlm') or vlm_note(b['analysis']['vlm'])}", ""]
    from . import narrative

    steps = narrative.beats(b)
    if steps:
        lines[-1:-1] = [T("叙事线", "Narrative") + ": " + " → ".join(
            f"#{s['shots'][0]}" + (f"-{s['shots'][-1]}" if len(s['shots']) > 1 else "") + f" {s['role_zh'] or (s['points'] or ['?'])[0][:16]}" for s in steps)]
    vc = b.get("video_context") or {}
    if vc.get("transcoded"):
        lines.append(T("平台转码: {p}（噪声类证据失效；原生 30fps 无重复帧: {n}）", "Platform transcode: {p} (noise evidence unusable; native 30fps without duplicate frames: {n})",
                       p=join(vc.get("platform", [])), n=vc.get("native30")))
    prov = b.get("provenance", {})
    if prov.get("aigc") or prov.get("hints"):
        lines.append(f"{T('元数据', 'Metadata')}: aigc={prov.get('aigc')} hints={prov.get('hints')}")
    from .aspects import shot_text
    from .memory import hint_for, patterns

    pats = patterns()
    low_n = sum(r["base"]["confidence"] < 0.6 for r in b["shots"])
    mark_low = low_n <= len(b["shots"]) / 2  # when most shots are low, one line says so instead of a tag on every row
    if not mark_low:
        sure = [str(r["index"]) for r in b["shots"] if r["base"]["confidence"] >= 0.6]
        lines.append(T("低置信: {n}/{m} 镜置信度 <0.6，都要复核", "Low confidence: {n}/{m} shots below 0.6, review them all", n=low_n, m=len(b["shots"]))
                     + (T("（只有 #{s} 不用）", " (all but #{s})", s=",".join(sure)) if sure else ""))
    notes: list[str] = []  # the same "待确认" sentence repeats across shots: number it, print each once below the table

    def note_ref(text: str) -> str:
        if text not in notes:
            notes.append(text)
        return T("待确认{i}", "open question {i}", i="①②③④⑤⑥⑦⑧⑨⑩"[notes.index(text)] if notes.index(text) < 10 else f"({notes.index(text) + 1})")

    for r in b["shots"]:
        base = r["base"]
        alt = next((kv for kv in sorted(base["probs"].items(), key=lambda kv: -kv[1]) if kv[0] != base["label"]), ("-", 0.0))
        det = r["deterministic"]["probs"]
        past = None if base["decided_by"] == "user" or r.get("review") else hint_for(max(det, key=det.get), pats)  # looked at: settled
        mat = (r.get("material") or {}).get("origin_zh", "")
        second = T("(用户纠正)", "(user correction)") if base["decided_by"] == "user" else T("(次选 {l} {p:.2f})", "(runner-up {l} {p:.2f})", l=alt[0], p=alt[1])
        lines.append(f"#{r['index']:>2} {r['start']:7.2f}-{r['end']:7.2f} {base['label']:<14} {base['confidence']:.2f} {second} "
                     f"| {T('素材', 'material')}:{mat} | {T('叠加', 'overlays')}:{','.join(sorted({l['kind'] for l in r.get('layers', [])})) or '-'} | {r['features'].get('camera')}"
                     + (T("  ← 低置信，需要复核", "  ← low confidence, review it") if mark_low and base["confidence"] < 0.6 else "")
                     + (f"  ← {note_ref(base['uncertain'])}" if base.get("uncertain") else "")
                     + (T("  ← 有分歧：{d}", "  ← disputed: {d}", d=base["disputed"]) if base.get("disputed") else "")
                     + (T("  ← 用户纠正过素材来源", "  ← material origin corrected by the user") if (r.get("material") or {}).get("user_corrected") else "")
                     + (f"  ← {past}" if past else "")
                     + (f" | {shot_text(r, brief=True)}" if r["base"]["label"] in ("live_action", "avatar") and shot_text(r, brief=True) else "")
                     + (T(" | 动效 {n} 个，元素截图 {f}", " | {n} motion events, element crops {f}", n=len(r["motion"].get("events", [])),
                          f=r["motion"]["elements_sheet"]) if r["base"]["label"] in ("code_render", "screen_capture")
                        and (r.get("motion") or {}).get("elements_sheet") else ""))
    if notes:
        lines += [f"{note_ref(n)}: {n}" for n in notes]
    if s.get("aspects"):
        lines += [""] + s["aspects"]
    from .entities import cast

    c = cast(b)
    if c["characters"] or c["scenes"]:
        lines.append("")
        for ch in c["characters"]:
            lines.append(f"{T('角色', 'Character')} {ch['id']} {ch['name']} | {ch['look']} | {T('镜头', 'shots')} {','.join(str(i) for i in ch['shots']) or '-'}")
        for sc in c["scenes"]:
            lines.append(f"{T('场景', 'Scene')} {sc['id']} {sc['where']} {sc['when']} | {sc['look']} | {T('镜头', 'shots')} {','.join(str(i) for i in sc['shots']) or '-'}")
    a = b.get("audio", {})
    if a.get("has_audio"):
        mu = a.get("music", {})
        lines += ["", f"{T('人声', 'Voice')}: {a.get('voice', {}).get('present')} ({a.get('voice', {}).get('ratio')}) | {T('音乐', 'Music')}: {mu.get('present')} "
                      f"{(T('无明显节拍', 'no beat') if mu.get('no_beat') else (str(mu['tempo_bpm']) + 'BPM' if mu.get('tempo_bpm') is not None else ''))} {(mu.get('key') or {}).get('tonic', '')}{(mu.get('key') or {}).get('mode', '')} | "
                      f"{T('音效', 'SFX')}: {_sfx_count(b)} | {T('卡点', 'beat-synced')}: {a.get('beat_synced_edit')}"]
        if (b.get("sound_sources") or {}).get("summary_zh"):
            lines.append(f"{T('声音来源', 'Sound sources')}: " + b["sound_sources"]["summary_zh"])
        if (b.get("stems") or {}).get("ok"):
            lines.append(T("音轨: stems/original.wav（原声） stems/vocals.wav（人声） stems/music.wav（配乐）",
                           "Stems: stems/original.wav (original) stems/vocals.wav (voice) stems/music.wav (music)"))
    pk = b.get("packaging")
    if pk:
        tag = T("包装", "Packaging")
        lines += [""] + [f"{tag}: {x}" for x in (pk.get("summary_zh") or [T("没有检出后期叠加的文字或贴纸", "no overlaid text or stickers detected")])]
        low = [st for st in pk.get("stickers", []) if not st.get("in_picture") and st.get("confidence") in ("low", "vlm")]
        if low:
            lines.append(f"{tag}: " + T("需要看图确认的贴纸 ", "stickers to confirm by eye ") + join(f"{st['id']} {st['t0']:.1f}-{st['t1']:.1f}s" for st in low)
                         + T("（截图在 packaging/）", " (crops under packaging/)"))
        if pk.get("files"):
            lines.append(f"{T('包装文件', 'Packaging files')}: " + " ".join(pk["files"].values()))
    from .moments import summary_line

    ml = summary_line(b)
    if ml:
        lines += ["", ml, T("（关键帧和片段在 moments/，说明见 video/moments.md）", "(key frames and clips under moments/, see video/moments.md)")]
    elif (b.get("moments") or {}).get("status") == "pending" and b["moments"].get("genre") in ("magic", "drama"):
        lines += ["", T("特殊时刻: 还没找（`rea-video moments <目录>`）", "Special moments: not looked for yet (`rea-video moments <dir>`)")
                  + (T("；这是魔术视频，建议找", "; a magic video: worth doing") if b["moments"].get("genre") == "magic" else "")]
    print("\n".join(lines))
    return 0


def _sfx_count(b: dict) -> str:
    sfx = (b.get("audio_plan") or {}).get("sfx_merged", [])
    maybe = sum(1 for e in sfx if e.get("confidence") == "low")
    sure = len(sfx) - maybe
    return f"{sure}" + (T(" + 可能 {m}（待确认）", " + {m} possible (unconfirmed)", m=maybe) if maybe else "")


def _cli_lang(argv: list[str] | None) -> str | None:
    """CLI language: an explicit --lang, then $REA_VIDEO_LANG, then prefs lang."""
    from .memory import pref

    argv = sys.argv[1:] if argv is None else argv
    for i, a in enumerate(argv):
        if a == "--lang" and i + 1 < len(argv):
            return argv[i + 1]
        if a.startswith("--lang="):
            return a.split("=", 1)[1]
    return os.environ.get("REA_VIDEO_LANG") or pref("lang")


def main(argv: list[str] | None = None) -> int:
    set_ui_lang(_cli_lang(argv))
    ap = argparse.ArgumentParser(prog="rea-video", description="逆向拆解视频：逐镜头判断实拍 / AI 生成 / 代码渲染 / 混合，并生成复刻方案")
    ap.add_argument("-v", "--verbose", action="store_true", help="输出调试日志与完整异常堆栈")
    ap.add_argument("--env-file", help="额外的 .env（例如 capsule-cinema/.env，用于 VLM 配置）")
    ap.add_argument("--lang", dest="root_lang", choices=LANGS, default=argparse.SUPPRESS,
                    help="命令行帮助和提示的语言：zh（默认）/ en；用在 decompose、apply-review 上时也决定报告语言")
    sub = ap.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("decompose", help="拆解一条视频")
    d.add_argument("video")
    d.add_argument("-o", "--out")
    d.add_argument("--vlm", action="store_true", help="启用多模态大模型（VLM）看画面逐镜判断；建议开，不开也能跑，只是实拍/AI/3D 的区分更弱")
    d.add_argument("--no-vlm", action="store_true", help="本次不开 VLM（覆盖 prefs 里的 vlm=on）")
    d.add_argument("--no-whole", action="store_true", help="跳过整片结构/文案 VLM 分析")
    d.add_argument("--no-ocr", action="store_true", help="不做 OCR（字幕/花字时间轴也会跳过，只剩贴纸检测）")
    d.add_argument("--ocr-lang", choices=OCR_LANGS, help="字幕/花字的语言：zh 中英（默认）、en 纯英文、ja 日文、ko 韩文（后三种首次使用自动下载识别模型）；也可用 prefs ocr_lang 设成默认")
    d.add_argument("--no-packaging", action="store_true", help="跳过剪辑包装层（整片字幕时间轴、花字、贴纸/动图、音效卡点）；省掉约每分钟 30–50 秒")
    d.add_argument("--lang", choices=LANGS, help="报告、结论和 VLM 描述的语言：zh（默认）/ en；按用户提问的语言选，也可用 prefs lang 设成默认")
    d.add_argument("--workers", type=int, default=3)
    d.add_argument("--max-vlm-shots", type=int, default=60, help="最多发给 VLM 的调用数（默认 60；镜头更多时优先看最拿不准的，其余只靠确定性取证）")
    d.add_argument("--engine", help="复刻方案按哪个视频模型规划（rea-video models 列出的 id；默认 prefs 里的 engine，否则 minimax-h3）")
    d.add_argument("--meta", help='平台元数据 JSON，例如 {"music": {"title": "xx", "author": "yy", "is_original": false, "popular": true}}')
    d.add_argument("--no-asr", action="store_true", help="不做本地语音识别（装了 rea-video[asr] 才会做：在人声干声上识别台词和时间，首次使用下载约 160 MB 模型）")
    d.add_argument("--asr-lang", choices=ASR_LANGS, help="台词的语言：auto（默认，SenseVoice 自动识别中/英/日/韩/粤）、bn 孟加拉语（换用孟加拉语识别模型，首次使用自动下载约 90 MB）；也可用 prefs asr_lang 设成默认")
    d.add_argument("--no-speakers", action="store_true", help="不区分说话人（装了 rea-video[asr] 才会做：在人声干声上分出谁在什么时候说话，多人时每人输出一条 stems/voice_S1.wav；首次使用下载约 35 MB 模型）")
    d.add_argument("--no-survey", action="store_true", help="开 VLM 时也不做总览 + 局部细看（只用切镜检测器的切点）")
    d.add_argument("--no-stems", action="store_true", help="不做人声/配乐分离（默认会输出 stems/original.wav、vocals.wav、music.wav）")
    d.add_argument("--no-moments", action="store_true", help="不找特殊时刻（魔术揭秘、反转、高潮、穿帮）；开 VLM 时默认会找，约多 3–5 次调用")
    d.set_defaults(func=cmd_decompose)

    st = sub.add_parser("stems", help="只把声音剥离成 原声 / 人声 / 配乐 三条轨")
    st.add_argument("video")
    st.add_argument("-o", "--out")
    st.set_defaults(func=cmd_stems)

    p = sub.add_parser("probe", help="只看容器元数据/来源线索")
    p.add_argument("video")
    p.add_argument("--tags", action="store_true")
    p.set_defaults(func=cmd_probe)

    t = sub.add_parser("tiles", help="按时间抽帧拼图，近距离检查某一段（agent 复核用）")
    t.add_argument("video")
    t.add_argument("--start", type=float, default=0.0)
    t.add_argument("--end", type=float)
    t.add_argument("--every", type=float, default=0.5)
    t.add_argument("--cols", type=int, default=6)
    t.add_argument("--cell", type=int, default=320)
    t.add_argument("--max", type=int, default=48)
    t.add_argument("--focus", help="只看画面的一块并放大到 --cell 宽：x0,y0,x1,y1（0-1，整幅画面坐标）；和 --grid 一起用时网格是这一块里的坐标")
    t.add_argument("--grid", action="store_true", help="每格画 0.1 一条的网格（整幅画面坐标，左上角 0,0），定位用")
    t.add_argument("-o", "--out", default="out/tiles.jpg")
    t.set_defaults(func=cmd_tiles)

    fr = sub.add_parser("frames", help="代码渲染镜头按场景切分，取原尺寸帧、画上去的那一层（抠图 + 采样点）和底色 / 背景光 / 前景颜色（decompose 会自动跑）")
    fr.add_argument("out_dir", help="decompose 的输出目录")
    fr.add_argument("--every", type=float, default=0.25, help="采样间隔秒数（默认 0.25）")
    fr.add_argument("--points", type=int, default=4000, help="每个场景取多少个采样点（默认 4000）")
    fr.add_argument("--all", action="store_true", help="所有镜头都做，不只是代码渲染镜头")
    fr.set_defaults(func=cmd_frames)

    sm = sub.add_parser("summary", help="紧凑打印拆解结果（低置信镜头会被标出来）")
    sm.add_argument("breakdown")
    sm.set_defaults(func=cmd_summary)

    rl = sub.add_parser("videomd", help="从 breakdown.json 重新生成给模型读的拆片包（VIDEO.md + video/）；decompose 和 apply-review 会自动生成")
    rl.add_argument("out_dir")
    rl.add_argument("--check", action="store_true", help="只校验目录是否符合 VIDEO.md 规范（https://github.com/videomd/videomd），不重写")
    rl.set_defaults(func=cmd_videomd)

    cl = sub.add_parser("clean-paths", help="清掉旧拆解包里的本机路径，方便分享；默认只报告，加 --apply 才改")
    cl.add_argument("dir", help="拆解包目录，或包含多个包的上级目录")
    cl.add_argument("--apply", action="store_true", help="真正改写文件")
    cl.set_defaults(func=cmd_clean_paths)

    pd = sub.add_parser("pdf", help="把 report.html 打印成 report.pdf（用本机的 Chrome / Chromium / Edge，折叠内容全部展开）")
    pd.add_argument("out_dir")
    pd.set_defaults(func=cmd_pdf)

    sv = sub.add_parser("survey", help="先看全片总览再局部细看：定切点、转场和每镜关键帧（JEV 格式问答）；decompose 会按结果切镜")
    sv.add_argument("video")
    sv.add_argument("-o", "--out")
    sv.add_argument("--vlm", action="store_true", help="用配置的 VLM 自动回答每一轮（同一轮的任务并发）")
    sv.add_argument("--no-vlm", action="store_true", help="本次不用 VLM（覆盖 prefs 里的 vlm=on）：输出任务，由能看图的 agent 回答")
    sv.add_argument("--no-detail", action="store_true", help="只定切点，不逐镜挑关键帧")
    sv.add_argument("--workers", type=int, default=4, help="VLM 并发数")
    sv.set_defaults(func=cmd_survey)

    mm = sub.add_parser("moments", help="找特殊时刻（魔术揭秘、反转、高潮、穿帮）：先通读台词和总览定段落，再逐段放大定关键帧，导出片段和关键帧")
    mm.add_argument("out_dir", help="decompose 的输出目录")
    mm.add_argument("--vlm", action="store_true", help="用配置的 VLM 自动回答（约 3–5 次调用）")
    mm.add_argument("--no-vlm", action="store_true", help="本次不用 VLM（覆盖 prefs 里的 vlm=on）：输出任务，由能看图的 agent 回答")
    mm.add_argument("--redo", action="store_true", help="丢掉上次的答案重新找")
    mm.set_defaults(func=cmd_moments)

    rv = sub.add_parser("review", help="能看图的 agent 当 VLM：生成逐镜看图任务和答案模板")
    rv.add_argument("out_dir", help="decompose 的输出目录")
    rv.add_argument("--force", action="store_true", help="覆盖已有的 review_answers.json")
    rv.set_defaults(func=cmd_review)

    ar = sub.add_parser("apply-review", help="把 agent 看图的答案并入结论，重写 breakdown.json 和报告")
    ar.add_argument("out_dir")
    ar.add_argument("answers", nargs="?", help="答案文件（默认 <out_dir>/review_answers.json）")
    ar.add_argument("--by", help="复核者名字（写进报告）")
    ar.add_argument("--lang", choices=LANGS, help="在这一步换报告语言：结论、证据和报告文字重新生成，VLM 已写好的描述和提示词保持原语言")
    ar.set_defaults(func=cmd_apply_review)

    for sp in sub.choices.values():  # also accept `rea-video decompose x.mp4 --env-file ...` and `<cmd> --lang en`
        sp.add_argument("--env-file", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
        if not any("--lang" in a.option_strings for a in sp._actions):
            sp.add_argument("--lang", choices=LANGS, default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    from .cli_en import localize

    localize(ap, ", ".join(LABELS))
    args = ap.parse_args(argv)
    if getattr(args, "lang", None) is None and getattr(args, "root_lang", None):
        args.lang = args.root_lang  # `rea-video --lang en decompose ...`: the subcommand's own default would drop it
    setup_logging(args.verbose)
    _env(args)
    from .media import MediaError

    try:
        return args.func(args)
    except MediaError as exc:  # missing ffmpeg / unreadable video: one line, not a traceback
        hint = ""
        if "not found on PATH" in str(exc):
            hint = U("\n安装 ffmpeg：macOS `brew install ffmpeg`，Ubuntu/Debian `sudo apt install ffmpeg`，Windows `winget install Gyan.FFmpeg`",
                     "\ninstall ffmpeg: macOS `brew install ffmpeg`, Ubuntu/Debian `sudo apt install ffmpeg`, Windows `winget install Gyan.FFmpeg`")
        print(f"rea-video: {exc}{hint}", file=sys.stderr)
        if args.verbose:
            raise
        return 2
    except FileNotFoundError as exc:  # wrong path to a video / breakdown.json / answers file
        if args.verbose:
            raise
        print("rea-video: " + U(f"找不到文件：{exc.filename}", f"file not found: {exc.filename}"), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
