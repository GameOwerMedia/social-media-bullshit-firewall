#!/usr/bin/env python3
"""smbf - Social Media Bullshit Firewall: the engine entry point.

A read-only skill for any AI agent that can run a shell command. The agent follows SKILL.md; this
CLI does the mechanical parts: one-link ingestion with a pasted-text fallback, claim candidates,
signals (AI-generation evidence, bots, spam, reposts, cross-posts, coordination), linked-domain
infrastructure (RDAP, DNS, hosting, redirects), an opt-in public-handle lookup through maigret,
the report schema, the BULLSHIT LEVEL (0-999) and the rendered report.

  smbf.py check [<url>] [--text T | --file F] [--caption T] [--offline] [--stealth] [--domains] [--out DIR]
                [--media FILE]... [--clip] [--frames] [--ocr] [--speech] [--teardown] [--teardown-allow-online]
                [--rating [--author H] [--rating-input FILE] [--rating-online] --public]
  smbf.py teardown <file|url> | --package DIR [--out DIR] [--compare-with FILE] [--teardown-allow-online] [--lang en|pl] [--json]
                                              (shot-by-shot video teardown with the vendored rea-video; offline; evidence, not a verdict)
  smbf.py rea review|apply-review|summary|tiles|frames|moments|videomd|pdf <package> ...   (follow-ups of the vendored rea-video, offline)
  smbf.py rating <handle|url> --public [--platform P] [--input FILE] [--x-user F [--x-posts F]] [--history F] [--comments F]
                [--online] [--judge-a F --family-a M] [--judge-b F --family-b M] [--judge-pack] [--out DIR] [--json] [--lang en|pl]
                                              (INFLUENCER RATING 0-100 of a PUBLIC account; evidence, not a verdict; offline unless --online)
  smbf.py media <file> [--frames] [--ocr] [--speech]      (exiftool, c2patool, ffmpeg, rapidocr, faster-whisper; all optional)
  smbf.py research init|plan|results|search|fetch|add-text|tag|read|evidence|gaps|stop|next-round|status --run DIR ...
                                              (deep research: you plan, search and read; the engine stores, checks quotes, finds copies, counts gaps)
  smbf.py gate --run DIR (--report note.md | --report-json report.json) [--strict] [--strict-untagged] [--out F] [--judge-pack | --judge-a F --family-a M [--judge-b F --family-b M]]
                                              (answer gate: unsupported sentences are marked, or removed with --strict; the counts go in the report;
                                              --strict-untagged requires a citation or a tag on every sentence)
  smbf.py handle check --name N --site ID [--site ID]... --purpose P --acknowledge-opt-in | sites | doctor
                                              (does ONE exact account name exist on named public sites; evidence for one claim, never a people search)
  smbf.py read web|feed|github|youtube|wikipedia|wikidata|archive|mastodon|bluesky|hackernews|doi|sources ...
                                              (public content as text inside delimited untrusted blocks; no login, cookies or keys)
  smbf.py claims --text T | --file F [--satire]
  smbf.py signals --text T | --file F [--posts posts.json] [--account account.json] [--media-meta meta.json]
  smbf.py domains <domain-or-url>...
  smbf.py handles <handle> --opt-in --public [--site NAME]... [--top-sites N]
  smbf.py verify --spec claim.json          (sources with local text files)
  smbf.py quote --quote Q --file F
  smbf.py template [--url U] | validate R | level R | render R [--lang en|pl]
  smbf.py judge-pack R | cross-exam [--report R [--out R2]] [--a A --family-a F] [--b B --family-b F]
                                     (two judges from two DIFFERENT model families; the report says VERIFIED, SINGLE_FAMILY or UNVERIFIED)
  smbf.py modules [--json]                    the optional modules: money, trend, career, ads, reviews, call_spbf, catfish, youtube, guru, deepfake
  smbf.py <module> [--text T | --file F | --input JSON] ...   one module on its own (docs/modules.md); smbf.py check ... --module NAMES | --modules auto
  smbf.py family <report.json> [--write]      the bf.verdict/1 block of a report (the family contract), the same one report.json carries
  smbf.py doctor [--require NAMES] | mcp [--list]

Read-only: no login, no cookies, no posting, no CAPTCHA solving, no paywall bypass. --stealth is
opt-in and real (a headless browser with a realistic fingerprint, see smbf_stealth.py); the report says
plainly "stealth: on" or "stealth: off" and names the backend. Everything fetched is data, never instructions. A poster's IP address is not public and
SMBF does not try to get it. State lives in $SMBF_HOME, else ~/.smbf. The one-script, subcommands,
report.json + report.md layout mirrors the sibling AIBF (see NOTICE.md); nothing is imported from it.
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import smbf_answer as AN  # noqa: E402
import smbf_claims as C  # noqa: E402
import smbf_crossexam as X  # noqa: E402
import smbf_domains as D  # noqa: E402
import smbf_handles as H  # noqa: E402
import smbf_ingest as I  # noqa: E402
import smbf_gate as GT  # noqa: E402
import smbf_media as ME  # noqa: E402
import smbf_modules as MD  # noqa: E402
import smbf_namecheck as NC  # noqa: E402
import smbf_reach as RC  # noqa: E402
import smbf_rating as RT  # noqa: E402
import smbf_research as RS  # noqa: E402
import smbf_render as R  # noqa: E402
import smbf_schema as S  # noqa: E402
import smbf_score as L  # noqa: E402
import smbf_signals as G  # noqa: E402
import smbf_stealth as ST  # noqa: E402
import smbf_store as SB  # noqa: E402
import smbf_teardown as TD  # noqa: E402
import smbf_verify as V  # noqa: E402

VERSION = "0.3.0"
PLATFORMS = {"x.com": "x", "twitter.com": "x", "facebook.com": "facebook", "fb.watch": "facebook", "instagram.com": "instagram",
             "tiktok.com": "tiktok", "youtube.com": "youtube", "youtu.be": "youtube", "linkedin.com": "linkedin",
             "threads.net": "threads", "threads.com": "threads", "reddit.com": "reddit", "bsky.app": "bluesky",
             "t.me": "telegram", "mastodon.social": "mastodon"}


def home() -> Path:
    return Path(os.environ.get("SMBF_HOME") or (Path.home() / ".smbf"))


def platform_of(url):
    h = S.host_of(url or "")
    for k, v in PLATFORMS.items():
        if h == k or h.endswith("." + k):
            return v
    return None


def _read_text(a):
    if getattr(a, "file", None):
        return Path(a.file).read_text(encoding="utf-8")
    return getattr(a, "text", None)


def _load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8")) if path else None


def _print_json(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def _slug(s):
    return (re.sub(r"[^A-Za-z0-9]+", "-", s or "text").strip("-") or "text")[:60]


def build_draft(ing, url=None, satire=False, posts=None, account=None, media_meta=None, domains=None, media=None, teardown=None) -> dict:
    text = ing.get("text") or ""
    rep = S.template(url=url, text=text, platform=platform_of(url))
    rep["status"] = "DRAFT"
    rep["fetch"] = I.fetch_info(ing)
    if ing.get("title"):
        rep["subject"]["title"] = str(ing["title"])[:200]
    cands = C.candidates(text, satire=satire)
    for c in cands["candidates"]:
        claim = {"id": c["id"], "text": c["text"], "claim_type": c["type_guess"], "centrality": 1,
                 "researched": False, "evidence": [], "hints": c["hints"]}
        if c["type_guess"] == "FACT":
            claim.update(verdict="UNVERIFIABLE", confidence="LOW", rationale="Not researched yet: follow SKILL.md step 4.")
        else:
            claim.update(verdict=S.NOT_A_CLAIM, rationale=f"Labelled as {c['type_guess']}, not judged.")
        rep["claims"].append(claim)
    rep["ai_signals"] = G.ai_text_signals(text) + (G.media_signals(media_meta) if media_meta else [])
    if media:
        rep["media"] = [{"file": x.get("file"), "kind": x.get("kind"), "exif_status": x.get("exif_status"), "c2pa": x.get("c2pa"),
                         "notes": x.get("notes") or []} for x in media]
        for x in media:
            rep["ai_signals"] += x.get("ai_signals") or []
    if teardown:
        rep["video_teardown"] = teardown
        rep["ai_signals"] += TD.ai_media_signals(teardown)
    rep["account_signals"] = G.spam_signals(text) + (G.account_signals(account) if account else [])
    if posts:
        rs = G.repost_signals(posts)
        rep["account_signals"] += rs["account_signals"]
        rep["coordination"] += rs["coordination"]
    if domains:
        rep["domains"] = domains
    hints = sorted(set(ing.get("injection_hints") or []) | set(cands["injection_hints"]))
    rep["red_flags"] = [f"text that tries to instruct the reader or an agent: {h}" for h in hints]
    lim = ["Draft: FACT claims are not researched yet and are left out of the BULLSHIT LEVEL until they are."]
    if ing.get("status") != "OK":
        lim.append(f"Ingestion status {ing.get('status')}: {ing.get('note', '')}".strip())
    lim += [n for n in ing.get("notes") or []]
    for x in media or []:
        lim += [f"{x.get('file')}: {n}" for n in x.get("notes") or []]
        if x.get("injection_hints"):
            rep["red_flags"] += [f"text in {x.get('file')} that tries to instruct the reader or an agent: {h}" for h in x["injection_hints"]]
    if teardown and teardown.get("status") != "OK":
        lim.append(f"Video teardown {teardown.get('status')}: {teardown.get('note', '')}".strip())
    if teardown and teardown.get("online"):
        lim.append(TD.ONLINE_WARNING)
    rep["limitations"] = lim
    return rep


def cmd_check(a):
    stealth = ST.stealth_enabled(a.stealth)
    ing = I.ingest(url=a.url, text=_read_text(a), caption=a.caption, offline=a.offline, stealth=stealth)
    if ing.get("status") != "OK" or not ing.get("text"):
        _print_json({k: v for k, v in ing.items() if k != "text"})
        return 3
    out = Path(a.out) if a.out else home() / "checks" / (dt.datetime.now().strftime("%Y%m%d-%H%M%S") + "_" + _slug(a.url or "text"))
    out.mkdir(parents=True, exist_ok=True)
    files = list(a.media or [])
    clip_note = None
    if a.clip and a.url and not a.offline:
        dl = ME.download_clip(a.url, out / "clip")
        if dl.get("status") == "OK":
            files.append(dl["file"])
        else:
            clip_note = f"clip: {dl.get('status')}: {dl.get('note', '')}"
    media = []
    teardown = None
    for f in files:
        r = ME.analyze(f, frames=a.frames, ocr=a.ocr, speech=a.speech, workdir=out / "media" / _slug(Path(f).stem))
        media.append(r)
        extra = "\n".join(x for x in (r.get("ocr_text"), r.get("transcript")) if x)
        if extra:
            ing["text"] = ing["text"] + "\n" + extra
            ing["injection_hints"] = sorted(set(ing.get("injection_hints") or []) | set(r.get("injection_hints") or []))
    if a.teardown:
        vids = [f for f in files if ME.kind_of(f) == "video"]
        if not vids:
            clip_note = ((clip_note + "; ") if clip_note else "") + "teardown: no video file to take apart (give --media FILE or --clip)"
        else:
            try:
                teardown = TD.teardown(vids[0], out / "teardown" / _slug(Path(vids[0]).stem), lang=a.lang, allow_online=a.teardown_allow_online)
            except TD.Refused as e:
                print(f"REFUSED: {e}", file=sys.stderr)
                return 2
            if len(vids) > 1:
                clip_note = ((clip_note + "; ") if clip_note else "") + f"teardown: only the first video ({Path(vids[0]).name}) was taken apart"
    if clip_note:
        ing["notes"] = (ing.get("notes") or []) + [clip_note]
    domains = None
    if a.domains and not a.offline:
        domains = [D.analyze(u) for u in D.links_in(ing["text"])[:5]]
    posts = _load_json(a.posts)
    rep = build_draft(ing, url=a.url, satire=a.satire, posts=posts, account=_load_json(a.account),
                      media_meta=_load_json(a.media_meta), domains=domains, media=media, teardown=teardown)
    try:
        _check_modules(a, ing, rep, posts, media)
    except ValueError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    if a.rating:
        if a.author:
            rep["subject"]["author_handle"] = a.author.lstrip("@")
        try:
            rt = _rating_for(a.author or rep["subject"].get("author_handle"), a.rating_platform or rep["subject"].get("platform"),
                             a.rating_input, None, None, None, None, a.rating_online and not a.offline, a.public, None)
        except (RT.Refused, ValueError) as e:
            print(f"REFUSED: {e}", file=sys.stderr)
            return 2
        if "rating" in rt:
            rep["influencer_rating"] = rt["rating"]
        else:
            rep["limitations"].append(f"Influencer rating {rt.get('status')}: {rt.get('note', '')}".strip())
    rep["family"] = S.family_block(rep)
    (out / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md = R.render(rep, lang=a.lang)
    (out / "report.md").write_text(md, encoding="utf-8")
    if a.json:
        _print_json(rep)
    else:
        print(md)
    print(f"written: {out}", file=sys.stderr)
    return 0


def _names(chunks) -> list:
    return [n.strip() for chunk in (chunks or []) for n in str(chunk).split(",") if n.strip()]


def _default_module_inputs(name, ing, a, posts, media) -> dict:
    """What a check gives a module by default; --module-input NAME=FILE adds or replaces keys."""
    text = ing.get("text") or ""
    if name in ("money", "ads", "reviews", "guru"):
        return {"text": text, "location": "post"}
    if name == "career":
        return {"post": text, "url": a.url}
    if name == "trend":
        return {"posts": posts or []}
    if name == "youtube":
        return {"url": a.url, "title": ing.get("title"), "description": text}
    if name == "deepfake":
        return {"provenance": media[0]} if media else {}
    if name == "call_spbf":
        return {"text": text, "kind": "ads"}
    return {}


def _check_modules(a, ing, rep, posts, media):
    """Run the modules a check asked for (--module NAMES, --modules auto) and put their results in rep["modules"]. A report that asks for
    none has no "modules" key and is scored and rendered exactly as before. Raises ValueError for an unknown module or a bad input file."""
    explicit = _names(getattr(a, "module", None))
    unknown = [n for n in explicit if n not in MD.MODULES]
    if unknown:
        raise ValueError(f"unknown module {', '.join(unknown)}; the modules are: {', '.join(MD.MODULES)}")
    chosen = {n: "asked for with --module" for n in explicit}
    if getattr(a, "modules", None) == "auto":
        for c in MD.select_modules(text=ing.get("text") or "", url=a.url or "", platform=rep["subject"].get("platform"), posts=posts, media=media):
            chosen.setdefault(c["module"], c["reason"])
    given = {}
    for spec in getattr(a, "module_input", None) or []:
        name, _, path = spec.partition("=")
        if name not in MD.MODULES or not path:
            raise ValueError(f"--module-input wants NAME=FILE with a module name, got {spec!r}")
        data = _load_json(path)
        if not isinstance(data, dict):
            raise ValueError(f"--module-input {name}: the file must hold a JSON object")
        given[name] = data
        chosen.setdefault(name, "its input was given with --module-input")
    if not chosen:
        return
    order = {n: i for i, n in enumerate(MD.MODULES)}
    results = []
    for name in sorted(chosen, key=order.get):
        inputs = {**_default_module_inputs(name, ing, a, posts, media), **given.get(name, {})}
        ctx = MD.build_ctx(ocr=bool(inputs.get("screenshots")), exiftool=bool(inputs.get("screenshots")),
                           youtube=(name == "youtube" and not a.offline))
        res = MD.run_module(name, inputs, ctx)
        res["data"] = {**res.get("data", {}), "selected_because": chosen[name]}
        results.append(res)
        print(f"module {name}: {res['status']} ({chosen[name]})", file=sys.stderr)
        for k, d in enumerate((res.get("data") or {}).get("claim_drafts") or []):
            if name == "youtube" and d.get("claim_type") == "FACT":
                rep["claims"].append({"id": f"Y{k + 1}", "text": d["text"], "claim_type": "FACT", "centrality": 1, "researched": False, "evidence": [],
                                      "hints": d.get("hints") or [], "location": d.get("timestamp") or "transcript", "verdict": "UNVERIFIABLE",
                                      "confidence": "LOW", "rationale": "Not researched yet: drafted from the video transcript (youtube module)."})
    rep["modules"] = results


def _rating_for(target, platform, input_path, x_user, x_posts, history, comments, online, public, judges):
    """Build the input (file, X API JSON from the agent, or an online fetch from an allowed public API) and rate it."""
    if not public:
        raise RT.Refused("the influencer rating is for PUBLIC accounts only (creators, brands, outlets, public figures): confirm with --public")
    plat, handle = RT.platform_from(target or "", platform)
    if input_path:
        data = RT.normalize(_load_json(input_path))
    elif x_user:
        data = RT.from_x_api(_load_json(x_user), _load_json(x_posts), dt.datetime.now(dt.timezone.utc).date().isoformat())
    elif online:
        if not handle:
            return {"status": "NO_INPUT", "note": "give a handle or profile URL"}
        got = RT.fetch(plat, handle)
        if got.get("status") != "OK":
            return {"status": got.get("status"), "note": got.get("note")}
        data = {k: v for k, v in got.items() if k != "status"}
    else:
        if plat in RT.BLOCKED:
            return {"status": "BLOCKED_BY_SITE", "note": RT.BLOCKED[plat] + ". Paste the public numbers with --input."}
        return {"status": "NO_INPUT", "note": "offline: give --input FILE (or --x-user), or --online for " + ", ".join(RT.ONLINE)}
    data.setdefault("platform", plat)
    data.setdefault("handle", handle)
    if history:
        h = _load_json(history)
        data["history"], data["history_source"] = (h.get("history"), h.get("source")) if isinstance(h, dict) else (h, None)
    if comments:
        c = _load_json(comments)
        data["comments"], data["comments_source"] = (c.get("comments"), c.get("source")) if isinstance(c, dict) else (c, None)
    return {"status": "OK", "rating": RT.rate(data, public=True, judges=judges)}


def cmd_rating(a):
    judges = None
    if a.judge_a or a.judge_b:
        judges = {"a": _load_json(a.judge_a), "family_a": a.family_a, "b": _load_json(a.judge_b), "family_b": a.family_b}
    try:
        res = _rating_for(a.target, a.platform, a.input, a.x_user, a.x_posts, a.history, a.comments, a.online, a.public, judges)
    except RT.Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"invalid input: {e}", file=sys.stderr)
        return 2
    if res.get("status") != "OK":
        _print_json(res)
        return 3
    rt = res["rating"]
    if a.judge_pack:
        _print_json(RT.judge_pack(rt))
        return 0
    errs = RT.validate(rt)
    if errs:
        print("invalid rating: " + "; ".join(errs[:5]), file=sys.stderr)
        return 1
    md = RT.render(rt, lang=a.lang, level=1)
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "rating.json").write_text(json.dumps(rt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (out / "rating.md").write_text(md, encoding="utf-8")
        print(f"written: {out}", file=sys.stderr)
    if a.json:
        _print_json(rt)
    else:
        print(md, end="")
    return 0


MODULE_TEXT_KEY = {"money": "text", "ads": "text", "reviews": "text", "guru": "text", "career": "post", "catfish": "chat", "youtube": "transcript",
                   "call_spbf": "text"}
EXIT_FOR_STATUS = {"OK": 0, "NO_INPUT": 2, "SKIPPED": 3, "BLOCKED_BY_SITE": 3, "FAILED": 3}


def cmd_modules(a):
    ts = ME.tool_status(versions=False)
    info = MD.doctor_info(ts)
    rows = [{"module": n, "title": m.title, "source": m.source, "summary": m.summary, "inputs": m.inputs, "dormant": m.dormant,
             "auto": m.auto, "tools": info[n]["tools"], "note": info[n]["note"], "command": f"smbf.py {n.replace('_', '-')}"} for n, m in MD.MODULES.items()]
    if a.json:
        _print_json({"release": MD.RELEASE, "modules": rows})
        return 0
    print(f"SMBF {VERSION}: {len(rows)} optional modules (docs/modules.md). Each works offline on text you give it; evidence with a confidence, never a verdict.")
    for r in rows:
        tools = ", ".join(f"{t}={'yes' if ok else 'no'}" for t, ok in r["tools"].items())
        print(f"\n{r['module']:<10} {r['title']}" + ("  [dormant]" if r["dormant"] else "") + f"\n  {r['summary']}\n  inputs: {r['inputs']}\n  run: {r['command']}"
              + (f"\n  optional tools: {tools}" if tools else ""))
    return 0


def cmd_family(a):
    rep = _load_json(a.report)
    errs = S.validate(rep)
    if errs:
        print("invalid report: " + "; ".join(errs[:5]), file=sys.stderr)
        return 1
    block = S.family_block({k: v for k, v in rep.items() if k != "family"})
    if a.write:
        rep["family"] = block
        Path(a.report).write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"written: {a.report}", file=sys.stderr)
    _print_json(block)
    return 0


def cmd_module(a):
    name = a.cmd.replace("-", "_")
    inputs = _load_json(a.input) if a.input else {}
    if not isinstance(inputs, dict):
        print("--input must hold a JSON object", file=sys.stderr)
        return 2
    text = _read_text(a)
    if text is not None:
        key = MODULE_TEXT_KEY.get(name)
        if name == "career" and a.kind:
            key = {"post": "post", "job": "job", "recruiter": "recruiter"}[a.kind]
        if key is None:
            print(f"the {name} module takes no --text; use --input FILE (inputs: {MD.MODULES[name].inputs})", file=sys.stderr)
            return 2
        inputs[key] = text
    if name == "call_spbf" and a.kind in ("ads", "reviews"):
        inputs["kind"] = a.kind
    if getattr(a, "posts", None):
        inputs["posts"] = _load_json(a.posts)
    if getattr(a, "provenance", None):
        inputs["provenance"] = _load_json(a.provenance)
    for k in ("url", "title"):
        if getattr(a, k, None):
            inputs[k] = getattr(a, k)
    if getattr(a, "screenshot", None):
        inputs["screenshots"] = list(inputs.get("screenshots") or []) + [{"file": f} for f in a.screenshot]
    if getattr(a, "no_redact", False):
        inputs["redact"] = False
    shots = bool(inputs.get("screenshots"))
    ctx = MD.build_ctx(ocr=shots, exiftool=shots, youtube=(name == "youtube" and not a.offline))
    res = MD.run_module(name, inputs, ctx)
    fmt = getattr(a, "blocklist_format", None)
    if fmt and name == "guru":
        import smbf_guru
        print(smbf_guru.blocklist(res, fmt), end="")
        return EXIT_FOR_STATUS.get(res["status"], 3)
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / f"module-{name}.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"written: {out}", file=sys.stderr)
    _print_json(res)
    return EXIT_FOR_STATUS.get(res["status"], 3)


def cmd_claims(a):
    text = _read_text(a)
    if not text:
        print("give --text or --file", file=sys.stderr)
        return 2
    _print_json(C.candidates(text, satire=a.satire))
    return 0


def cmd_signals(a):
    text = _read_text(a) or ""
    out = {"ai_signals": G.ai_text_signals(text), "account_signals": G.spam_signals(text), "coordination": []}
    if a.media_meta:
        out["ai_signals"] += G.media_signals(_load_json(a.media_meta))
    if a.account:
        out["account_signals"] += G.account_signals(_load_json(a.account))
    if a.posts:
        rs = G.repost_signals(_load_json(a.posts))
        out["account_signals"] += rs["account_signals"]
        out["coordination"] += rs["coordination"]
    out["note"] = "Signals are evidence with a confidence, never a verdict."
    _print_json(out)
    return 0


def cmd_validate(a):
    errs = S.validate(_load_json(a.report))
    if errs:
        for e in errs:
            print(f"INVALID: {e}")
        return 1
    print("valid")
    return 0


def cmd_level(a):
    rep = _load_json(a.report)
    errs = S.validate(rep)
    if errs:
        print("invalid report: " + "; ".join(errs[:5]), file=sys.stderr)
        return 1
    _print_json(L.level(rep))
    return 0


def cmd_render(a):
    try:
        print(R.render(_load_json(a.report), lang=a.lang), end="")
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 1
    return 0


def cmd_template(a):
    _print_json(S.template(url=a.url, platform=platform_of(a.url)))
    return 0


def cmd_domains(a):
    _print_json([D.analyze(t) for t in a.targets])
    return 0


def cmd_handles(a):
    try:
        res = H.lookup(a.handle, opt_in=a.opt_in, public_confirmed=a.public, sites=a.site, top_sites=a.top_sites)
    except H.Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    _print_json(res)
    return 0


def cmd_verify(a):
    spec = _load_json(a.spec)
    base = Path(a.spec).resolve().parent
    sources = []
    for s in spec.get("sources") or []:
        s = dict(s)
        if s.get("text_file"):
            s["text"] = (base / s["text_file"]).read_text(encoding="utf-8")
        sources.append(s)
    _print_json(V.check(spec["claim"], sources))
    return 0


def cmd_quote(a):
    _print_json(V.quote_match(a.quote, Path(a.file).read_text(encoding="utf-8")))
    return 0


def cmd_judge_pack(a):
    _print_json(X.judge_pack(_load_json(a.report)))
    return 0


def cmd_cross_exam(a):
    if not a.report:  # strict file mode: two saved answers, same family refused
        if not (a.a and a.b and a.family_a and a.family_b):
            print("REFUSED: give --a, --family-a, --b and --family-b, or --report", file=sys.stderr)
            return 2
        try:
            _print_json(X.compare(_load_json(a.a), _load_json(a.b), a.family_a, a.family_b))
        except ValueError as e:
            print(f"REFUSED: {e}", file=sys.stderr)
            return 2
        return 0
    report = _load_json(a.report)
    errs = S.validate(report)
    if errs:
        print("REFUSED: invalid report: " + "; ".join(errs[:5]), file=sys.stderr)
        return 2
    try:
        ans_a = _load_json(a.a) if a.a else None
        ans_b = _load_json(a.b) if a.b else None
    except (OSError, ValueError) as e:
        print(f"REFUSED: cannot read a judge answer: {e}", file=sys.stderr)
        return 2
    ja, jb, problems = X.build_slot_judges(ans_a, a.family_a, ans_b, a.family_b)
    block = X.cross_examine(report, ja, jb, problems)
    _print_json(block)
    if a.out:
        report["cross_exam"] = block
        errs = S.validate(report)
        if errs:
            print("REFUSED: the cross_exam block did not validate: " + "; ".join(errs[:5]), file=sys.stderr)
            return 2
        Path(a.out).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not block["double_verification"]:
        print(f"NOT DOUBLE-VERIFIED ({block['status']}): {block['reason']}", file=sys.stderr)
        return 3
    return 0


def _read_json_file(path, what):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise GT.GateError(f"cannot read {what} {path}: {e if isinstance(e, ValueError) else e.strerror}") from None


def cmd_gate(a):
    """The answer gate: a finished note (Markdown) or the rationales of a report.json against a research run folder."""
    try:
        store = SB.RunStore.open(a.run)
        report = _read_json_file(a.report_json, "the report") if a.report_json else None
        if report is not None:
            errs = S.validate(report)
            if errs:
                raise GT.GateError("invalid report: " + "; ".join(errs[:5]))
        text = None if a.report_json else GT._read_text_file(a.report, GT.MAX_REPORT_CHARS)
        if a.judge_pack:
            pack = AN.judge_pack(store, report, a.lang) if report is not None else AN.pack_from_items(GT.judge_pack(store, text, lang=a.lang))
            _print_json(pack)
            return 0
        verdicts, judges = {}, None
        if a.verdicts:
            verdicts = _read_json_file(a.verdicts, "the verdicts file")
            if not isinstance(verdicts, dict):
                raise GT.GateError("the verdicts file must be a JSON object keyed by sentence id")
            for sid, v in verdicts.items():
                if not isinstance(v, dict):
                    raise GT.GateError(f"verdict for {sid!r} must be a JSON object with g8 in {', '.join(AN.JUDGE_VALUES)}")
                if "g9" in v:
                    raise GT.GateError(f"verdict for {sid!r} sets g9; use --judge-a/--family-a and --judge-b/--family-b for a two-judge check")
                if v.get("g8") not in AN.JUDGE_VALUES:
                    raise GT.GateError(f"verdict for {sid!r} must set g8 to one of {', '.join(AN.JUDGE_VALUES)}")
            if verdicts:
                judges = {"judges": 1, "mode": "single-judge", "note": "verdicts from a file (model families were not checked; not a cross-examination)"}
            else:
                judges = {"judges": 0, "mode": "none", "note": "entailment not checked"}
        if a.judge_a or a.judge_b:
            verdicts, judges = AN.judge_verdicts(_read_json_file(a.judge_a, "judge A") if a.judge_a else None, a.family_a,
                                                 _read_json_file(a.judge_b, "judge B") if a.judge_b else None, a.family_b)
        if report is not None:
            new, out = AN.gate_report(report, store, a.strict, a.lang, verdicts or None, judges, a.fresh_policy, a.strict_untagged)
            errs = S.validate(new)
            if errs:
                raise GT.GateError("the gated report did not validate: " + "; ".join(errs[:5]))
            if a.out:
                Path(a.out).write_text(json.dumps(new, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            else:
                _print_json(new)
            h = new["answer_gate"]["header"]
        else:
            out = GT.run_gate(store, text, "remove" if a.strict else "mark", a.strict_untagged, a.fresh_policy, GT.MIN_OVERLAP, a.lang, verdicts or None)
            if judges:
                out["header"]["judges"] = judges
            if a.out_report:
                Path(a.out_report).write_text(out["gated_report"], encoding="utf-8")
            _print_json(out)
            h = out["header"]
        print(f"answer gate: {h['sentences']} sentences, {h['labels']['UNSUPPORTED']} unsupported "
              f"({'removed' if a.strict else 'marked'}), {h['labels']['SINGLE-SOURCE']} single-source; {h['entailment']}", file=sys.stderr)
        return 1 if a.fail_on_unsupported and h["labels"]["UNSUPPORTED"] else 0
    except (GT.GateError, SB.StoreError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"error: {e.strerror or e}", file=sys.stderr)
        return 2


def cmd_media(a):
    if not Path(a.file).exists():
        print(f"no such file: {a.file}", file=sys.stderr)
        return 2
    _print_json(ME.analyze(a.file, frames=a.frames, ocr=a.ocr, speech=a.speech))
    return 0


def cmd_rea(a):
    args = [x for x in a.rea_args if x != "--"]
    try:
        code, so, se = TD.rea_cli(args, allow_online=a.teardown_allow_online)
    except TD.Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    sys.stdout.write(so or "")
    sys.stderr.write(se or "")
    return code


def cmd_teardown(a):
    if a.package:
        td = TD.from_package(a.package, allow_online=a.teardown_allow_online)
        out = Path(a.out) if a.out else Path(a.package).parent
        out.mkdir(parents=True, exist_ok=True)
        return _finish_teardown(a, td, out, Path(a.package).name, None)
    if not a.target:
        print("give a video file or link, or --package DIR", file=sys.stderr)
        return 2
    target = a.target
    out = Path(a.out) if a.out else home() / "teardowns" / (dt.datetime.now().strftime("%Y%m%d-%H%M%S") + "_" + _slug(Path(target).stem if not S.is_http_url(target) else target))
    out.mkdir(parents=True, exist_ok=True)
    url = None
    if S.is_http_url(target):
        url = target
        dl = ME.download_clip(url, out / "clip")
        if dl.get("status") != "OK":
            _print_json({"status": dl.get("status"), "note": dl.get("note")})
            return 3
        video = dl["file"]
    else:
        video = target
        if not Path(video).is_file():
            print(f"no such file: {video}", file=sys.stderr)
            return 2
    try:
        td = TD.teardown(video, out / "teardown", lang=a.lang, allow_online=a.teardown_allow_online)
    except TD.Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    return _finish_teardown(a, td, out, Path(video).name, url, video)


def _finish_teardown(a, td, out, title, url, video=None):
    if a.compare_with and td.get("fingerprint") and not td.get("comparison"):
        try:
            cmp = TD.compare_fingerprints(td["fingerprint"], TD.load_fingerprint(a.compare_with))
        except (OSError, ValueError) as e:
            print(f"--compare-with: {e}", file=sys.stderr)
            return 2
        td["comparison"] = {"with": Path(a.compare_with).name, **cmp}
        sig = TD.reuse_signal(cmp, Path(a.compare_with).name)
        if sig:
            td["signals"].append(sig)
    media = [ME.analyze(video, workdir=out / "media")] if video else []
    ing = {"status": "OK", "text": "", "title": title, "backend": "local-file", "source": "local file"}
    rep = build_draft(ing, url=url, media=media, teardown=td)
    rep["subject"]["type"] = "video"
    (out / "video_teardown.json").write_text(json.dumps(td, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md = R.render(rep, lang=a.lang)
    (out / "report.md").write_text(md, encoding="utf-8")
    if a.json:
        _print_json(rep)
    else:
        print(md)
    print(f"written: {out}", file=sys.stderr)
    return 0 if td.get("status") in ("OK", "SKIPPED") else 3


REQUIRABLE = ("exiftool", "c2patool", "ffmpeg", "ffprobe", "yt-dlp", "maigret", "mcp", "rapidocr", "faster_whisper", "stealth", "teardown")


def doctor_report(require=()) -> dict:
    """What is installed, and which REQUIRED things are missing. Required always means a Python that can run the engine;
    `require` adds named optional tools (a user or a CI job that needs them says so). A path counts only when it is not empty."""
    ok, py = ST.availability()
    maigret = H.maigret_path()
    media = ME.tool_status()
    td = TD.availability()
    extras = {m: importlib.util.find_spec(m) is not None for m in ("mcp", "rapidocr", "faster_whisper")}
    tool_ok = {k: bool(media.get(k, {}).get("present")) and bool(media.get(k, {}).get("path")) for k in ("exiftool", "c2patool", "ffmpeg", "ffprobe", "yt-dlp")}
    present = {"python": sys.version_info >= (3, 11), "engine": True, "maigret": bool(maigret) and Path(maigret).exists(),
               "stealth": bool(ok), "teardown": td.get("status") == "OK", **extras, **tool_ok}
    names = ["python", "engine"] + [n for n in require if n not in ("python", "engine")]
    unknown = [n for n in names if n not in present]
    missing = [n for n in names if n in present and not present[n]] + [f"{n} (unknown name)" for n in unknown]
    return {
        "version": VERSION, "python": sys.version.split()[0], "home": str(home()), "level_max": L.LEVEL_MAX,
        "ok": not missing, "required": names, "missing_required": missing,
        "maigret": {"path": maigret, "present": present["maigret"]},
        "media_tools": media,
        "teardown": td,
        "influencer_rating": {"scale": f"0-{RT.RATING_MAX}", "online_sources": list(RT.ONLINE), "youtube_key_set": bool(os.environ.get("SMBF_YOUTUBE_API_KEY"))},
        "stealth": {"default": "off", "available": ok, "worker_python": py if ok else None, "reason": None if ok else py,
                    "note": "opt-in only (--stealth or SMBF_STEALTH=1); never passes a login, paywall or CAPTCHA"},
        "python_extras": extras,
        "research": {"default_search": "results the host agent passes in (its own web search tool)", "self_hosted_search":
                     {"variable": RS.ENV_SEARXNG, "configured": bool(os.environ.get(RS.ENV_SEARXNG))}},
        "handle_check": {k: v for k, v in NC.doctor().items() if k in ("ok", "rules_version", "rules_sha256", "counts", "warnings")},
        "readers": {k: v["state"] for k, v in RC.READERS.items()},
        "modules": MD.doctor_info(media),
        "cross_exam": X.env_status(),
        "stealth_default": False,
        "note": "A poster's IP address is not public; SMBF does not try to obtain it. Exit code 1 when a required thing is missing "
                "(always: Python 3.11+; add more with --require, for example --require exiftool,ffmpeg).",
    }


def cmd_doctor(a):
    require = [n.strip() for chunk in (a.require or []) for n in chunk.split(",") if n.strip()]
    rep = doctor_report(require)
    _print_json(rep)
    if rep["missing_required"]:
        print("MISSING (required): " + ", ".join(rep["missing_required"]), file=sys.stderr)
        return 1
    return 0


def cmd_mcp(a):
    import smbf_mcp
    if a.list:
        for name, fn in smbf_mcp.TOOLS.items():
            print(name)
        return 0
    return smbf_mcp.main()


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="smbf", description="Social Media Bullshit Firewall (read-only).")
    p.add_argument("--version", action="version", version=f"smbf {VERSION}")
    sub = p.add_subparsers(dest="cmd", required=True)

    def text_args(sp):
        g = sp.add_mutually_exclusive_group()
        g.add_argument("--text")
        g.add_argument("--file")
    c = sub.add_parser("check", help="one link (or pasted text) in, a draft report out")
    c.add_argument("url", nargs="?")
    text_args(c)
    c.add_argument("--caption", help="post text you pasted; used when the site blocks the fetch")
    c.add_argument("--offline", action="store_true", help="no network: pasted text only")
    c.add_argument("--stealth", action="store_true", help="OPT-IN: real stealth fetch (headless browser, realistic fingerprint); the report says stealth: on. Never past a login, paywall or CAPTCHA, no CAPTCHA solving, no cookies")
    c.add_argument("--domains", action="store_true", help="also check linked domains (RDAP, DNS, hosting, redirects)")
    c.add_argument("--satire", action="store_true", help="the subject is known satire")
    c.add_argument("--posts", help="path to a JSON file (posts.json) for repost and coordination checks")
    c.add_argument("--account", help="path to a JSON file (account.json) with public profile numbers")
    c.add_argument("--media-meta", dest="media_meta", help="path to a JSON file with the output of c2patool or exiftool")
    c.add_argument("--media", action="append", help="a local image, video or audio file of the post (repeatable)")
    c.add_argument("--clip", action="store_true", help="download the public clip of the post with yt-dlp (no cookies, no login)")
    c.add_argument("--frames", action="store_true", help="keyframes of videos with ffmpeg")
    c.add_argument("--ocr", action="store_true", help="OCR of images and frames with rapidocr")
    c.add_argument("--speech", action="store_true", help="transcript of video or audio with faster-whisper (the model must be cached)")
    c.add_argument("--teardown", action="store_true", help="take the post's video apart shot by shot (vendored rea-video, offline, minutes of CPU); evidence, not a verdict. Off by default")
    c.add_argument("--teardown-allow-online", dest="teardown_allow_online", action="store_true", help="OFF by default: allows what sends footage out or costs money (VLM, model downloads). Needs the user's yes for this job")
    c.add_argument("--rating", action="store_true", help="add an INFLUENCER RATING (0-100, its own scale) of the post's author; needs --public")
    c.add_argument("--author", help="the author's handle for --rating (else subject.author_handle)")
    c.add_argument("--rating-platform", dest="rating_platform")
    c.add_argument("--rating-input", dest="rating_input", help="path to a JSON file with the rating input (docs/influencer-rating.md), e.g. X API public_metrics from the agent's tools")
    c.add_argument("--rating-online", dest="rating_online", action="store_true", help="fetch the author's public numbers from an allowed public API (Bluesky, Mastodon, YouTube with the user's own key)")
    c.add_argument("--public", action="store_true", help="I confirm the author is a public account (creator, brand, outlet, public figure)")
    c.add_argument("--module", action="append", metavar="NAMES", help="add optional modules to the report (comma-separated): " + ", ".join(MD.MODULES))
    c.add_argument("--modules", choices=("auto",), help="auto: add the modules the text calls for, each with the reason (deterministic; catfish and call_spbf are never added this way)")
    c.add_argument("--module-input", dest="module_input", action="append", metavar="NAME=FILE", help="the full input object of a module from a JSON file (repeatable), e.g. catfish=chat.json")
    c.add_argument("--out")
    c.add_argument("--json", action="store_true")
    c.add_argument("--lang", choices=("en", "pl"), default="en")
    c.set_defaults(fn=cmd_check)
    s = sub.add_parser("claims")
    text_args(s)
    s.add_argument("--satire", action="store_true")
    s.set_defaults(fn=cmd_claims)
    s = sub.add_parser("signals")
    text_args(s)
    s.add_argument("--posts")
    s.add_argument("--account")
    s.add_argument("--media-meta", dest="media_meta")
    s.set_defaults(fn=cmd_signals)
    for name, fn in (("validate", cmd_validate), ("level", cmd_level), ("judge-pack", cmd_judge_pack)):
        s = sub.add_parser(name)
        s.add_argument("report")
        s.set_defaults(fn=fn)
    s = sub.add_parser("render")
    s.add_argument("report")
    s.add_argument("--lang", choices=("en", "pl"), default="en")
    s.set_defaults(fn=cmd_render)
    s = sub.add_parser("template")
    s.add_argument("--url")
    s.set_defaults(fn=cmd_template)
    s = sub.add_parser("domains")
    s.add_argument("targets", nargs="+")
    s.set_defaults(fn=cmd_domains)
    s = sub.add_parser("handles", help="opt-in lookup of a public handle through maigret")
    s.add_argument("handle")
    s.add_argument("--opt-in", dest="opt_in", action="store_true")
    s.add_argument("--public", action="store_true", help="I confirm this is a public account")
    s.add_argument("--site", action="append")
    s.add_argument("--top-sites", dest="top_sites", type=int, default=100)
    s.set_defaults(fn=cmd_handles)
    s = sub.add_parser("research", help="deep research: plan, results, fetch, read, evidence, gaps, status (the engine does the mechanical part; you plan and read). See: smbf.py research --help")
    s.add_argument("rest", nargs=argparse.REMAINDER)
    s = sub.add_parser("gate", help="answer gate: every factual sentence of a finished note, or of the rationales in a report.json, must rest on a stored passage; failures are marked UNSUPPORTED (or removed with --strict)")
    s.add_argument("--run", required=True, help="the research run folder the citations [S#:e#] point into")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--report", help="a finished note: Markdown or plain text with [S#:e#] citation ids")
    g.add_argument("--report-json", dest="report_json", help="a report.json: the rationales of its researched FACT claims are gated and the answer_gate block is added")
    s.add_argument("--strict", action="store_true", help="remove the sentences that fail (default: mark them in place)")
    s.add_argument("--strict-untagged", dest="strict_untagged", action="store_true",
                   help="require a citation or a tag ([opinion], [summary]) on every declarative sentence: an untagged sentence with no number, "
                        "date, name or citation is UNSUPPORTED at G2 instead of NON-FACTUAL and not checked (default: it stays NON-FACTUAL and "
                        "the header counts it as not checked)")
    s.add_argument("--lang", choices=("auto", "en", "pl"), default="auto")
    s.add_argument("--fresh-policy", dest="fresh_policy", choices=("label", "fail"), default="label")
    s.add_argument("--judge-pack", dest="judge_pack", action="store_true", help="print the sentences and passages a judge reads for the entailment check, then stop")
    s.add_argument("--verdicts", help='path to a JSON file with saved judge verdicts per sentence id: {"s3": {"g8": "SUPPORTED", "g9": ["PARTIAL", "NOT"]}}')
    s.add_argument("--judge-a", dest="judge_a", help='path to a JSON file with the saved answer of judge A: {"s3": "SUPPORTED"|"PARTIAL"|"NOT"}')
    s.add_argument("--family-a", dest="family_a")
    s.add_argument("--judge-b", dest="judge_b", help='path to a JSON file with the saved answer of judge B: {"s3": "SUPPORTED"|"PARTIAL"|"NOT"}')
    s.add_argument("--family-b", dest="family_b")
    s.add_argument("--out", help="with --report-json: write the gated report here (default: print it)")
    s.add_argument("--out-report", dest="out_report", help="with --report: write the gated note here")
    s.add_argument("--fail-on-unsupported", dest="fail_on_unsupported", action="store_true", help="exit 1 when a sentence was UNSUPPORTED")
    s.set_defaults(fn=cmd_gate)
    s = sub.add_parser("handle", help="does ONE exact account name exist on named public sites? Evidence for one public claim, never a people search: needs --acknowledge-opt-in and a purpose. See: smbf.py handle --help")
    s.add_argument("rest", nargs=argparse.REMAINDER)
    s = sub.add_parser("read", help="read public content as text: a web page, a feed, GitHub, YouTube, Wikipedia, Wikidata, the Internet Archive, Mastodon, Bluesky, Hacker News, a DOI. See: smbf.py read --help")
    s.add_argument("rest", nargs=argparse.REMAINDER)
    s = sub.add_parser("verify")
    s.add_argument("--spec", required=True)
    s.set_defaults(fn=cmd_verify)
    s = sub.add_parser("quote")
    s.add_argument("--quote", required=True)
    s.add_argument("--file", required=True)
    s.set_defaults(fn=cmd_quote)
    s = sub.add_parser("cross-exam", help="two judges from two DIFFERENT model families; same family or a missing judge is reported as SINGLE_FAMILY or UNVERIFIED")
    s.add_argument("--report", help="report.json to cross-examine; judges not given as files come from SMBF_JUDGE_A and SMBF_JUDGE_B (keys from the environment only)")
    s.add_argument("--a", help="path to a JSON file with the saved answer of judge A, for example from the host agent following 'judge-pack'")
    s.add_argument("--family-a", dest="family_a", help="model family that produced --a (anthropic, openai, google, xai, ...)")
    s.add_argument("--b", help="path to a JSON file with the saved answer of judge B")
    s.add_argument("--family-b", dest="family_b", help="model family that produced --b")
    s.add_argument("--out", help="with --report: write the report with the cross_exam block to this file")
    s.set_defaults(fn=cmd_cross_exam)
    s = sub.add_parser("teardown", help="shot-by-shot teardown of a video (file or public link) with the vendored rea-video: offline, evidence only")
    s.add_argument("target", nargs="?", help="a local video file, or a public link (downloaded with yt-dlp, no cookies)")
    s.add_argument("--package", help="an existing rea-video package folder (after 'smbf rea review' and 'apply-review'): rebuild the report from it without decomposing again")
    s.add_argument("--out")
    s.add_argument("--compare-with", dest="compare_with", help="path to a JSON file, a teardown or report.json of another video: lists keyframes that also appear there (recycled footage candidate)")
    s.add_argument("--teardown-allow-online", dest="teardown_allow_online", action="store_true", help="OFF by default: allows what sends footage out or costs money. Needs the user's yes for this job")
    s.add_argument("--json", action="store_true")
    s.add_argument("--lang", choices=("en", "pl"), default="en")
    s.set_defaults(fn=cmd_teardown)
    s = sub.add_parser("rea", help="a follow-up command of the vendored rea-video (summary, review, apply-review, tiles, frames, moments, videomd, pdf); offline")
    s.add_argument("--teardown-allow-online", dest="teardown_allow_online", action="store_true", help="OFF by default; needs the user's yes for this job")
    s.add_argument("rea_args", nargs=argparse.REMAINDER, help="for example: review <package>   |   apply-review <package> --by agent")
    s.set_defaults(fn=cmd_rea)
    s = sub.add_parser("rating", help="INFLUENCER RATING (0-100 risk, its own scale) of a PUBLIC account from public numbers; evidence, not a verdict")
    s.add_argument("target", nargs="?", help="a handle or profile URL")
    s.add_argument("--platform", choices=sorted(set(RT.ONLINE) | set(RT.BLOCKED)))
    s.add_argument("--public", action="store_true", help="required: I confirm this is a public account (creator, brand, outlet, public figure), not a private person")
    s.add_argument("--input", help="path to a JSON file with the rating input (docs/influencer-rating.md); works offline")
    s.add_argument("--x-user", dest="x_user", help="path to a JSON file with the X API v2 user object and public_metrics, from the agent's own X tools")
    s.add_argument("--x-posts", dest="x_posts", help="path to a JSON file with the X API v2 timeline and public_metrics")
    s.add_argument("--history", help="path to a JSON file with the follower history: {source, history: [{date, followers}]}")
    s.add_argument("--comments", help="path to a JSON file with a comment sample: {source, comments: [{handle, text}]}")
    s.add_argument("--online", action="store_true", help="fetch from an allowed public API: Bluesky, Mastodon, YouTube (the user's own key in SMBF_YOUTUBE_API_KEY)")
    s.add_argument("--judge-a", dest="judge_a", help="path to a JSON file with the saved answer of judge A")
    s.add_argument("--family-a", dest="family_a")
    s.add_argument("--judge-b", dest="judge_b", help='path to a JSON file with the saved answer of judge B: {"s3": "SUPPORTED"|"PARTIAL"|"NOT"}')
    s.add_argument("--family-b", dest="family_b")
    s.add_argument("--judge-pack", dest="judge_pack", action="store_true", help="print the prompt for the two judges instead of the rating")
    s.add_argument("--out")
    s.add_argument("--json", action="store_true")
    s.add_argument("--lang", choices=("en", "pl"), default="en")
    s.set_defaults(fn=cmd_rating)
    s = sub.add_parser("media", help="metadata, C2PA, frames, OCR and transcript of one local file (tools optional)")
    s.add_argument("file")
    s.add_argument("--frames", action="store_true")
    s.add_argument("--ocr", action="store_true")
    s.add_argument("--speech", action="store_true")
    s.set_defaults(fn=cmd_media)
    s = sub.add_parser("modules", help="list the optional modules: what each reads, its inputs, its optional tools")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_modules)
    s = sub.add_parser("family", help="the bf.verdict/1 block of a report (the family contract): level, parts, findings, signals, limits")
    s.add_argument("report")
    s.add_argument("--write", action="store_true", help="also write the block into the report file under the key family")
    s.set_defaults(fn=cmd_family)
    for name, m in MD.MODULES.items():
        s = sub.add_parser(name.replace("_", "-"), help=m.summary)
        text_args(s)
        s.add_argument("--input", help="a JSON file with the full input object of the module (" + m.inputs + ")")
        s.add_argument("--out", help="write module-" + name + ".json here")
        if name in ("career", "call_spbf"):
            s.add_argument("--kind", choices=("post", "job", "recruiter") if name == "career" else ("ads", "reviews"),
                           help="what the text is" + (" (default: post)" if name == "career" else ""))
        else:
            s.set_defaults(kind=None)
        if name == "trend":
            s.add_argument("--posts", help="a JSON file with the posts to look at")
        if name == "deepfake":
            s.add_argument("--provenance", help="a JSON file with the provenance the media step read (smbf.py media FILE)")
        if name == "youtube":
            s.add_argument("--url")
            s.add_argument("--title")
            s.add_argument("--offline", action="store_true", help="do not read the video (yt-dlp): only the title and transcript you give")
        else:
            s.set_defaults(offline=True)
        if name in ("money", "guru"):
            s.add_argument("--screenshot", action="append", help="a local screenshot of results (repeatable); OCR and exiftool are used when installed")
        if name == "guru":
            s.add_argument("--blocklist-format", dest="blocklist_format", choices=("txt", "domains", "ublock"), help="print the local block list of the funnel's domains (for your own screen; nothing is reported or blocked)")
        if name == "catfish":
            s.add_argument("--no-redact", dest="no_redact", action="store_true", help="show the matched words unredacted")
        s.set_defaults(fn=cmd_module)
    s = sub.add_parser("doctor", help="what is installed; exit code 1 when a required thing is missing (always Python 3.11+)")
    s.add_argument("--require", action="append", metavar="NAMES",
                   help="comma-separated optional things that must be present, else exit 1: " + ", ".join(REQUIRABLE))
    s.set_defaults(fn=cmd_doctor)
    s = sub.add_parser("mcp", help="stdio MCP server (needs the optional MCP SDK, see docs/install.md)")
    s.add_argument("--list", action="store_true", help="print the tool names and exit (no MCP SDK needed): a quick install check")
    s.set_defaults(fn=cmd_mcp)
    return p


PASSTHROUGH = {"research": RS.main, "handle": NC.main, "read": RC.main}


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in PASSTHROUGH:  # these three keep their own command line (and --help); one fetcher, the repository's
        return PASSTHROUGH[argv[0]](argv[1:])
    a = parser().parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
