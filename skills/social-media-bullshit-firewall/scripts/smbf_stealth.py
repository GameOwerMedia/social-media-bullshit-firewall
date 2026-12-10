"""smbf_stealth - the opt-in stealth fetch backend. Runs only with --stealth (or SMBF_STEALTH=1).

What "stealth" means here, plainly:
  * a real headless Chromium (patchright, through Scrapling's StealthyFetcher) with a real browser
    fingerprint: realistic headers and user agent, canvas noise, WebRTC leak blocking, genuine TLS and
    JavaScript behaviour; if the browser path fails, Scrapling's Fetcher with curl_cffi Chrome TLS
    impersonation and realistic headers is tried next;
  * it exists for plain bot checks that a normal client trips over. It is not a way past a wall.

What stays out of scope, in the code and in the policy (docs/ethics-and-limits.md):
  * no login, no cookies, no stored or reused session (the browser starts clean every time);
  * no paywall or account bypass; a login, paywall or CAPTCHA page still ends as BLOCKED_BY_SITE;
  * no CAPTCHA solving of any kind: solve_cloudflare is explicitly False, and no third-party solving
    service is used. (AIBF's stealth path turns solve_cloudflare on; SMBF deliberately does not.)

The fetch runs in a separate worker process (this file with --worker) under the interpreter that has
Scrapling, by default a dedicated venv (SMBF_STEALTH_PYTHON), so a heavy browser never loads into the
engine and can be killed by PID on timeout. Every request the browser makes is checked: non-http(s)
schemes and non-public hosts are aborted, which also covers redirects.

The guard fails CLOSED. If it cannot be installed (this Scrapling version has no `page_setup`, `page.route` raises, or the
callback is never run), the browser tier does not run and no page is returned: Scrapling itself only logs an error when
`page_setup` raises and then navigates anyway, so the worker closes the page and takes the context offline in that case,
and discards whatever the fetch returned. An error inside the request handler aborts that request. Both tiers also run
through the local host-guard proxy (smbf_clipguard.GuardedProxy), which resolves each host once and connects only to the
checked public address; if the proxy refused any hop, the page is discarded.

Adapted from the sibling AIBF's fetch_scrapling_stealth (aibf_trace.py; see NOTICE.md); no code is imported.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import smbf_clipguard
import smbf_net
import smbf_tools as T

BACKEND_BROWSER = "scrapling StealthyFetcher (patchright Chromium, headless)"
BACKEND_IMPERSONATE = "scrapling Fetcher (curl_cffi Chrome TLS impersonation, realistic headers)"
MAX_HTML = 5_000_000
MAX_REDIRECTS = 5


def stealth_enabled(flag: bool = False) -> bool:
    """Stealth is opt-in: only --stealth or SMBF_STEALTH=1 turns it on."""
    return bool(flag) or os.environ.get("SMBF_STEALTH", "").strip() == "1"


def worker_python():
    """The interpreter that has Scrapling: SMBF_STEALTH_PYTHON, else SMBF_TOOLS_DIR/smbf-venv, else None."""
    return T.find_python("SMBF_STEALTH_PYTHON")


def availability():
    py = worker_python()
    if not py:
        return False, "no interpreter with Scrapling found (set SMBF_STEALTH_PYTHON; see docs/osint-tools.md)"
    return True, py


def _allowed_host(host, resolver=None):
    try:
        return smbf_net.host_is_public(host, resolver)[0]
    except Exception:  # fail closed
        return False


def _allowed_url(url, resolver=None):
    try:
        p = urlsplit(url)
    except ValueError:
        return False
    if p.scheme in ("data", "blob", "about"):
        return True
    return p.scheme in ("http", "https") and _allowed_host(p.hostname, resolver)


def make_route_guard(resolver=None):
    """Playwright route handler: abort every request to a non-http(s) scheme or a non-public host. Any error aborts."""
    def handler(route):
        try:
            ok = _allowed_url(route.request.url, resolver)
        except Exception:  # fail closed: a guard that cannot decide does not let the request through
            ok = False
        try:
            route.continue_() if ok else route.abort()
        except Exception:
            try:
                route.abort()
            except Exception:
                pass
    return handler


def _page_html(page):
    raw = getattr(page, "html_content", None) or str(getattr(page, "body", "") or "")
    return raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw


def _go_offline(page):
    """The guard could not be installed: make sure the page makes no request at all."""
    for act in (lambda: page.context.set_offline(True), lambda: page.close()):
        try:
            act()
        except Exception:
            pass


def worker_fetch(url, *, stealthy_cls=None, fetcher_cls=None, resolver=None, connector=None):
    """Runs inside the worker. Returns the result dict; never raises."""
    if not _allowed_url(url, resolver) or urlsplit(url).scheme not in ("http", "https"):
        return {"ok": False, "error": "refused: not a public http(s) URL"}
    errors = []
    with smbf_clipguard.GuardedProxy(resolver=resolver, connector=connector) as guard:
        try:
            if stealthy_cls is None:
                from scrapling.fetchers import StealthyFetcher as stealthy_cls
            route_guard = make_route_guard(resolver)
            state = {"installed": False}

            def page_setup(page):
                try:
                    page.route("**/*", route_guard)
                    state["installed"] = True
                except Exception:
                    _go_offline(page)  # Scrapling logs an exception here and navigates anyway: stop it
                    raise
            opts = dict(headless=True, network_idle=True, timeout=60000, solve_cloudflare=False,
                        hide_canvas=True, block_webrtc=True, page_setup=page_setup, proxy=guard.url)
            page = None
            for drop in ([], ["hide_canvas", "block_webrtc"]):  # page_setup and proxy are never dropped: no guard, no browser
                try:
                    page = stealthy_cls.fetch(url, **{k: v for k, v in opts.items() if k not in drop})
                    break
                except TypeError as e:
                    if "page_setup" in str(e):
                        return {"ok": False, "tier": "browser", "notes": errors,
                                "error": "refused: this Scrapling version has no page_setup, so the request guard cannot be installed"}
                    if "proxy" in str(e):
                        return {"ok": False, "tier": "browser", "notes": errors,
                                "error": "refused: this Scrapling version has no proxy option, so the pinned guard cannot be installed"}
            if guard.refused:
                refused = list(guard.refused)
                return {"ok": False, "tier": "browser", "refused_by_guard": refused[:5], "notes": errors,
                        "error": "refused: the browser tried to reach a disallowed host or port: " + "; ".join(refused[:3])}
            if page is None:
                raise RuntimeError("StealthyFetcher.fetch accepted none of the option sets")
            if not state["installed"]:
                return {"ok": False, "tier": "browser", "notes": errors,
                        "error": "refused: the request guard was not installed, the browser result was discarded"}
            final = str(getattr(page, "url", "") or url)
            if not _allowed_url(final, resolver):
                return {"ok": False, "tier": "browser", "error": "refused: the browser ended on a non-public host"}
            return {"ok": True, "tier": "browser", "backend": BACKEND_BROWSER, "status": getattr(page, "status", None),
                    "final_url": final, "html": _page_html(page)[:MAX_HTML], "solve_cloudflare": False, "headless": True,
                    "cookies_reused": False, "notes": errors}
        except Exception as e:  # browser missing, timeout, crash: try the TLS-impersonating client next
            if guard.refused:
                refused = list(guard.refused)
                return {"ok": False, "tier": "browser", "refused_by_guard": refused[:5], "notes": errors,
                        "error": "refused: the browser tried to reach a disallowed host or port: " + "; ".join(refused[:3])}
            errors.append(f"browser tier failed: {type(e).__name__}: {str(e)[:160]}")
        try:
            if fetcher_cls is None:
                from scrapling.fetchers import Fetcher as fetcher_cls
            cur = url
            for _ in range(MAX_REDIRECTS + 1):
                if not _allowed_url(cur, resolver) or urlsplit(cur).scheme not in ("http", "https"):
                    return {"ok": False, "tier": "impersonate", "error": "refused: redirect to a non-public host", "notes": errors}
                page = fetcher_cls.get(cur, impersonate="chrome", stealthy_headers=True, follow_redirects=False, timeout=30, proxy=guard.url)
                if guard.refused:
                    refused = list(guard.refused)
                    return {"ok": False, "tier": "impersonate", "refused_by_guard": refused[:5], "notes": errors,
                            "error": "refused: a connection was refused by the host guard: " + "; ".join(refused[:3])}
                loc = None
                try:
                    loc = (getattr(page, "headers", None) or {}).get("location") or (getattr(page, "headers", None) or {}).get("Location")
                except AttributeError:
                    loc = None
                if loc and 300 <= int(getattr(page, "status", 0) or 0) < 400:
                    cur = urljoin(cur, loc)
                    continue
                return {"ok": True, "tier": "impersonate", "backend": BACKEND_IMPERSONATE, "status": getattr(page, "status", None),
                        "final_url": cur, "html": _page_html(page)[:MAX_HTML], "solve_cloudflare": False, "headless": False,
                        "cookies_reused": False, "notes": errors}
            return {"ok": False, "tier": "impersonate", "error": "too many redirects", "notes": errors}
        except Exception as e:
            if guard.refused:
                refused = list(guard.refused)
                return {"ok": False, "tier": "impersonate", "refused_by_guard": refused[:5], "notes": errors,
                        "error": "refused: a connection was refused by the host guard: " + "; ".join(refused[:3])}
            errors.append(f"impersonate tier failed: {type(e).__name__}: {str(e)[:160]}")
    return {"ok": False, "error": "; ".join(errors)[:400], "notes": errors}


def fetch_stealth(url, runner=None, timeout=120):
    """Parent side: run the worker under the Scrapling interpreter and parse its JSON line."""
    ok, py = availability()
    if not ok:
        return {"ok": False, "error": py}
    cmd = [py, str(Path(__file__).resolve()), "--worker", url]
    env = T.safe_env()  # the browser worker never sees API keys or proxies
    if os.environ.get("PLAYWRIGHT_BROWSERS_PATH"):
        env["PLAYWRIGHT_BROWSERS_PATH"] = os.environ["PLAYWRIGHT_BROWSERS_PATH"]
    if "PLAYWRIGHT_BROWSERS_PATH" not in env:
        browsers = T.find_dir("SMBF_STEALTH_BROWSERS", "smbf-venv/browsers", "browsers")
        if browsers.is_dir():
            env["PLAYWRIGHT_BROWSERS_PATH"] = str(browsers)
    env["PYTHONUTF8"] = "1"
    if runner is None:
        from smbf_proc import run as runner_fn
        code, out, err = runner_fn(cmd, timeout, env)
    else:
        code, out, err = runner(cmd, timeout, env)
    lines = [ln for ln in (out or "").splitlines() if ln.startswith("{")]
    if not lines:
        return {"ok": False, "error": f"stealth worker gave no result (exit {code}): {(err or '').strip()[-200:]}"}
    try:
        return json.loads(lines[-1])
    except ValueError:
        return {"ok": False, "error": "stealth worker result was not JSON"}


def _main(argv):
    if len(argv) >= 2 and argv[0] == "--worker":
        for stream in (sys.stdout,):
            try:
                stream.reconfigure(encoding="utf-8")
            except (AttributeError, ValueError):
                pass
        print(json.dumps(worker_fetch(argv[1]), ensure_ascii=False))
        return 0
    print("smbf_stealth is used by smbf.py check --stealth; the worker mode is internal", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
