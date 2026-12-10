"""smbf_media - the media path: metadata, provenance, clip download, frames, OCR and transcript.

Every tool is optional and called as a separate program (exiftool, c2patool, ffmpeg, yt-dlp) or an
optional Python package (rapidocr, faster-whisper). A missing tool never stops the check: the step is
skipped and the report says so. Programs are found through an environment variable (SMBF_EXIFTOOL,
SMBF_C2PATOOL, SMBF_FFMPEG, SMBF_YTDLP), the known install folder or PATH.

Evidence, not a verdict: a C2PA manifest that declares AI generation, a metadata field that names a
generative tool, a missing manifest, or visual artifacts reviewed by the agent become AI media signals
with a confidence. A missing manifest proves nothing (it is corroboration only), and a manifest can be
stripped or forged. Media files, OCR text, transcripts and metadata are untrusted data, never instructions.
Public media only: yt-dlp runs with --ignore-config and no cookies, through the local host-guard proxy of smbf_clipguard
(every hop must be a public address); a login or paywall ends the download.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import os
import re
import shutil
from pathlib import Path

import smbf_clipguard
import smbf_proc
import smbf_signals as G
from smbf_claims import injection_hints
from smbf_ingest import host_is_public
from smbf_schema import is_http_url

import smbf_tools as T
ENV = {"exiftool": "SMBF_EXIFTOOL", "c2patool": "SMBF_C2PATOOL", "ffmpeg": "SMBF_FFMPEG", "ffprobe": "SMBF_FFPROBE", "yt-dlp": "SMBF_YTDLP"}
VERSION_ARGS = {"exiftool": ["-ver"], "c2patool": ["--version"], "ffmpeg": ["-version"], "ffprobe": ["-version"], "yt-dlp": ["--version"]}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".heic"}
VIDEO_EXT = {".mp4", ".webm", ".mkv", ".mov", ".m4v", ".avi"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"}
SKIP_TAG = re.compile(r"(thumbnail|preview|icc_profile|makernote|jumb|binary|image data)", re.I)
NO_MANIFEST = re.compile(r"(no claim|no manifest|not found|no c2pa|no jumbf|no content credentials)", re.I)


def find_tool(name: str):
    found = T.find_program(name, ENV.get(name, ""), use_path=False)
    if found:
        return found
    if name == "yt-dlp":
        app = os.environ.get("APPDATA")
        if app:
            for p in glob.glob(str(Path(app) / "Python" / "Python3*" / "Scripts" / "yt-dlp.exe")):
                return p
    return shutil.which(name)


def tool_status(run=smbf_proc.run, versions=True) -> dict:
    out = {}
    for name in ("exiftool", "c2patool", "ffmpeg", "ffprobe", "yt-dlp"):
        path = find_tool(name)
        ent = {"present": bool(path), "path": path}
        if path and versions:
            code, so, se = run([path, *VERSION_ARGS[name]], 20)
            first = (so or se or "").strip().splitlines()
            ent["version"] = first[0][:80] if code == 0 and first else None
        out[name] = ent
    for mod in ("rapidocr", "faster_whisper"):
        out[mod] = {"present": importlib.util.find_spec(mod) is not None}
    return out


def kind_of(path: str) -> str:
    ext = Path(path).suffix.lower()
    return "image" if ext in IMAGE_EXT else "video" if ext in VIDEO_EXT else "audio" if ext in AUDIO_EXT else "other"


def read_exif(path, run=smbf_proc.run) -> dict:
    tool = find_tool("exiftool")
    if not tool:
        return {"status": "MISSING", "note": "exiftool not installed: metadata signals skipped"}
    code, out, err = run([tool, "-json", "-G1", "-a", "-u", "-api", "largefilesupport=1", str(Path(path).resolve())], 60)
    if code != 0 and not out.strip():
        return {"status": "ERROR", "note": f"exiftool failed (exit {code}): {(err or '').strip()[:150]}"}
    try:
        data = json.loads(out)[0]
    except (ValueError, IndexError):
        return {"status": "ERROR", "note": "exiftool output was not JSON"}
    tags = {}
    for k, v in data.items():
        if k == "SourceFile" or SKIP_TAG.search(k):
            continue
        tags[k] = v if isinstance(v, (int, float, bool)) else str(v)[:200]
    return {"status": "OK", "tags": tags, "tool": "exiftool"}


def read_c2pa(path, run=smbf_proc.run) -> dict:
    tool = find_tool("c2patool")
    if not tool:
        return {"status": "MISSING", "note": "c2patool not installed: provenance check skipped"}
    code, out, err = run([tool, str(Path(path).resolve())], 60)
    text = (out or "") + "\n" + (err or "")
    try:
        manifest = json.loads(out)
    except ValueError:
        manifest = None
    if isinstance(manifest, dict) and manifest.get("manifests") is not None:
        issues = []
        vs = manifest.get("validation_status")
        if isinstance(vs, list):
            issues = [str(x.get("code") if isinstance(x, dict) else x)[:80] for x in vs]
        return {"status": "OK", "manifest": manifest, "validation_issues": issues, "tool": "c2patool"}
    if NO_MANIFEST.search(text):
        return {"status": "NO_MANIFEST", "tool": "c2patool"}
    return {"status": "ERROR", "note": f"c2patool failed (exit {code}): {text.strip()[:150]}"}


def _drop_manifest_noise(manifest: dict) -> dict:
    """Keep assertions and generators; drop thumbnails and signature blobs before reading as data."""
    return json.loads(json.dumps(manifest, default=str)[:400000])


def media_evidence(exif: dict, c2pa: dict) -> tuple:
    """(ai_signals, provenance summary): signals are evidence with a confidence, never a verdict."""
    sigs = []
    if exif.get("status") == "OK":
        sigs += G.media_signals(exif["tags"])
    prov = {"c2pa": c2pa.get("status"), "exif": exif.get("status")}
    if c2pa.get("status") == "OK":
        sigs += G.media_signals(_drop_manifest_noise(c2pa["manifest"]))
        n = len(c2pa.get("validation_issues") or [])
        prov["c2pa"] = "manifest present" + (f", {n} validation problem(s): " + ", ".join(c2pa["validation_issues"][:4]) if n else ", no validation problems reported")
        prov["note"] = "a valid manifest shows who signed which edits, not that the content is true"
    elif c2pa.get("status") == "NO_MANIFEST":
        prov["c2pa"] = "no manifest"
        sigs.append({"signal": "no C2PA manifest (absence proves nothing; corroboration only)", "modality": "media", "confidence": 0.2,
                     "evidence": ["c2patool found no manifest"], "tool": "c2patool",
                     "note": "most real photos have none either; counts only together with other signals"})
    seen, uniq = set(), []
    for s in sigs:
        key = (s["signal"], tuple(s.get("evidence") or []))
        if key not in seen:
            seen.add(key)
            uniq.append(s)
    return uniq, prov


def download_clip(url, outdir, run=smbf_proc.run, host_check=None, resolver=None, connector=None) -> dict:
    """Download the public clip of a post with yt-dlp, with the same host guard as the plain fetch on EVERY connection.

    The first host is checked here. yt-dlp then runs through a local guard proxy (smbf_clipguard) that resolves each host
    once, refuses non-public addresses and connects to the checked address, so redirects, embedded URLs, manifests and DNS
    rebinding cannot reach an internal host. A hop the guard refuses ends the download; the note says which host."""
    if not is_http_url(url):
        return {"status": "REFUSED", "note": "not an http(s) URL"}
    from urllib.parse import urlsplit
    ok, why = (host_check or host_is_public)(urlsplit(url).hostname)
    if not ok:
        return {"status": "REFUSED", "note": why}
    tool = find_tool("yt-dlp")
    if not tool:
        return {"status": "MISSING", "note": "yt-dlp not installed: clip download skipped"}
    outdir = Path(outdir).resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    before = {p.resolve() for p in outdir.iterdir()}
    with smbf_clipguard.GuardedProxy(resolver=resolver, connector=connector) as guard:
        cmd = [tool, "--ignore-config", "--proxy", guard.url, "--no-playlist", "--no-warnings", "--max-filesize", "200M",
               "-f", "best[height<=720]/best",
               "--write-subs", "--write-auto-subs", "--sub-langs", "en.*,pl.*", "--print", "after_move:filepath",
               "-o", str(outdir / "%(id)s.%(ext)s"), "--", url]
        code, out, err = run(cmd, 600)
        refused = list(guard.refused)
    files = [ln.strip() for ln in (out or "").splitlines() if ln.strip() and Path(ln.strip()).exists()]
    if refused:
        for f in files:
            p = Path(f)
            try:
                rp = p.resolve()
                if rp.is_relative_to(outdir) and rp not in before and p.is_file():
                    p.unlink()
            except OSError:
                pass
        for p in list(outdir.iterdir()):
            try:
                if p.resolve() not in before and p.is_file():
                    p.unlink()
            except OSError:
                pass
        return {"status": "REFUSED", "refused_by_guard": refused[:5],
                "note": "a connection yt-dlp tried to make was refused by the host guard (non-public address, plain http or a "
                        "port that is not allowed): " + "; ".join(refused[:3])}
    if code != 0 or not files:
        low = (err or "").lower()
        wall = any(w in low for w in ("login", "sign in", "private", "cookies", "age", "members"))
        return {"status": "BLOCKED_BY_SITE" if wall else "FAILED",
                "note": "no public clip could be downloaded (no cookies or login are used): " + (err or "").strip()[-160:]}
    subs = sorted(str(p) for p in outdir.glob("*.vtt")) + sorted(str(p) for p in outdir.glob("*.srt"))
    return {"status": "OK", "file": files[-1], "subtitles": subs, "tool": "yt-dlp"}


def extract_frames(video, outdir, max_frames=12, run=smbf_proc.run) -> dict:
    tool = find_tool("ffmpeg")
    if not tool:
        return {"status": "MISSING", "files": [], "note": "ffmpeg not installed: frames skipped"}
    outdir = Path(outdir).resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    cmd = [tool, "-hide_banner", "-loglevel", "error", "-y", "-i", str(Path(video).resolve()), "-vf",
           "select='gt(scene,0.3)+eq(n,0)',scale='min(1280,iw)':-2", "-fps_mode", "vfr", "-frames:v", str(max_frames),
           str(outdir / "frame_%03d.png")]
    code, _, err = run(cmd, 300)
    files = sorted(str(p) for p in outdir.glob("frame_*.png"))
    if code != 0 and not files:
        return {"status": "ERROR", "files": [], "note": f"ffmpeg failed (exit {code}): {(err or '').strip()[:150]}"}
    return {"status": "OK", "files": files, "tool": "ffmpeg"}


def _block_ocr_downloads():
    """RapidOCR fetches a model file the first time it needs one that is not installed. SMBF does not allow that unless
    SMBF_OCR_ALLOW_DOWNLOAD=1 (the same rule as the transcript models and the teardown). Returns a function that restores
    the original, or None when this RapidOCR version has no download hook to close (the caller then says so)."""
    try:
        from rapidocr.utils import download_file as df
        cls = df.DownloadFile
        original = cls.__dict__["_make_http_request"]  # the raw classmethod object, so restoring it is exact
    except (ImportError, AttributeError, KeyError):
        return None

    def refuse(url, logger=None):
        raise df.DownloadFileException(f"model download blocked: {url}")
    cls._make_http_request = staticmethod(refuse)

    def restore():
        cls._make_http_request = original
    return restore


def ocr_images(files, engine=None) -> dict:
    note, restore = None, None
    try:
        if engine is None:
            if importlib.util.find_spec("rapidocr") is None:
                return {"status": "MISSING", "text": "", "note": "rapidocr not installed: OCR skipped"}
            restore = None if os.environ.get("SMBF_OCR_ALLOW_DOWNLOAD") == "1" else _block_ocr_downloads()
            if restore is None and os.environ.get("SMBF_OCR_ALLOW_DOWNLOAD") != "1":
                note = "this rapidocr version has no download hook SMBF can close: if its models are not installed it may fetch them"
            try:
                from rapidocr import RapidOCR
                engine = RapidOCR()
            except Exception as e:
                blocked = "download blocked" in str(e) or type(e).__name__ == "DownloadFileException"
                return {"status": "ERROR", "text": "",
                        "note": ("rapidocr needs a model that is not installed and SMBF does not download models (set SMBF_OCR_ALLOW_DOWNLOAD=1 to allow it)"
                                 if blocked else f"rapidocr could not start: {type(e).__name__}")}
        parts = []
        for f in files[:20]:
            try:
                res = engine(str(f))
                txts = getattr(res, "txts", None)
                if txts is None and isinstance(res, tuple):
                    txts = [r[1] for r in (res[0] or [])]
                line = " ".join(str(t) for t in (txts or []) if str(t).strip())
                if line:
                    parts.append(f"[{Path(f).name}] {line}")
            except Exception as e:
                if "download blocked" in str(e) or type(e).__name__ == "DownloadFileException":
                    return {"status": "ERROR", "text": "",
                            "note": "rapidocr needs a model that is not installed and SMBF does not download models (set SMBF_OCR_ALLOW_DOWNLOAD=1 to allow it)"}
                parts.append(f"[{Path(f).name}] OCR error: {type(e).__name__}")
        return {"status": "OK", "text": "\n".join(parts)[:20000], "tool": "rapidocr", **({"note": note} if note else {})}
    finally:
        if restore:
            restore()


def transcribe(path, model_factory=None) -> dict:
    if model_factory is None:
        if importlib.util.find_spec("faster_whisper") is None:
            return {"status": "MISSING", "text": "", "note": "faster-whisper not installed: transcript skipped"}
        allow = os.environ.get("SMBF_WHISPER_ALLOW_DOWNLOAD") == "1"
        name = os.environ.get("SMBF_WHISPER_MODEL", "base")

        def model_factory():
            from faster_whisper import WhisperModel
            return WhisperModel(name, device="cpu", compute_type="int8", local_files_only=not allow)
    try:
        model = model_factory()
        segs, info = model.transcribe(str(path), vad_filter=True)
        text = " ".join(s.text.strip() for s in segs)
        return {"status": "OK", "text": text[:50000], "language": getattr(info, "language", None), "tool": "faster-whisper"}
    except Exception as e:
        return {"status": "ERROR", "text": "", "note": f"transcript skipped ({type(e).__name__}); the model must be cached, or set SMBF_WHISPER_ALLOW_DOWNLOAD=1"}


def analyze(path, *, frames=False, ocr=False, speech=False, workdir=None, run=smbf_proc.run, ocr_engine=None, model_factory=None) -> dict:
    """Metadata and provenance for one local file, plus optional frames, OCR and transcript. Never raises for a missing tool."""
    path = str(path)
    res = {"file": Path(path).name, "kind": kind_of(path), "notes": []}
    if not Path(path).exists():
        return {**res, "status": "NO_FILE", "notes": ["file not found"], "ai_signals": []}
    exif = read_exif(path, run)
    c2pa = read_c2pa(path, run)
    for r in (exif, c2pa):
        if r.get("note"):
            res["notes"].append(r["note"])
    sigs, prov = media_evidence(exif, c2pa)
    res.update(status="OK", exif_status=exif["status"], c2pa=prov, ai_signals=sigs)
    work = Path(workdir or (Path(path).parent / (Path(path).stem + "_smbf")))
    images = [path] if res["kind"] == "image" else []
    if frames and res["kind"] == "video":
        fr = extract_frames(path, work / "frames", run=run)
        res["frames"] = fr.get("files", [])
        if fr.get("note"):
            res["notes"].append(fr["note"])
        images += res["frames"]
    text = []
    if ocr and images:
        o = ocr_images(images, ocr_engine)
        res["ocr_text"] = o.get("text", "")
        if o.get("note"):
            res["notes"].append(o["note"])
        text.append(o.get("text", ""))
    if speech and res["kind"] in ("video", "audio"):
        t = transcribe(path, model_factory)
        res["transcript"] = t.get("text", "")
        if t.get("note"):
            res["notes"].append(t["note"])
        text.append(t.get("text", ""))
    res["injection_hints"] = injection_hints("\n".join(text))
    res["untrusted"] = True
    return res
