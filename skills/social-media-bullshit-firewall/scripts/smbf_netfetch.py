"""smbf_netfetch - the one fetcher for the research engine, the readers, the name check and the page fetch of `check`.

The address rules live in ONE place, smbf_net (which addresses are public, resolve once, connect to the address that was
checked). This module adds what a fetch needs on top of it and nothing that decides about addresses: the URL rules, the
redirect loop, the size and time caps, and the response shape the other modules expect.

The contract of a fetcher
    http_get(url, method="GET", headers=None) -> object with
        .status     int, final HTTP status
        .headers    mapping of response headers (names lower-case)
        .body       bytes (at most the fetcher's own cap)
        .url        final URL after redirects
        .truncated  bool, True when the body was cut at the cap
    It raises FetchError (or a subclass) on a transport failure and Refused when the address guard refuses a destination
    (a private address, a refused redirect hop). Refused is final: nothing reads it as "no answer".

What the fetcher guarantees
  * http and https only, ports 80 and 443 only, no credentials in the URL, no local host names (.local, .internal, .lan);
  * every resolved address must be public (smbf_net.ip_is_public); the socket connects to an address that was checked, so
    DNS cannot change between the check and the connect; every redirect hop goes through the same check;
  * proxy environment variables are ignored, no cookie jar, caller-supplied Cookie, Authorization and Proxy-Authorization
    headers are dropped, only GET and HEAD are sent;
  * the body is capped (compressed and decompressed), redirects are capped, every socket operation has a timeout, and one
    overall deadline ends a body that is sent one byte at a time.

`user_instance_get` is the one deliberate exception: a GET to a URL that the user put into their own environment (a
self-hosted search instance). It refuses every target that is not localhost or a loopback address, whatever the caller
checked before; the research module calls it only when the user set SMBF_SEARXNG_ALLOW_LOCALHOST=1, and never follows its
redirects with it. It is never used for a URL that came from a page, a search result or a model.
"""
from __future__ import annotations

import http.client
import ipaddress
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from dataclasses import dataclass, field

import smbf_net

__all__ = ["FetchError", "Refused", "Response", "make_fetcher", "address_problem", "url_problem", "input_problem", "user_instance_get"]

DEFAULT_TIMEOUT = 20.0
DEFAULT_MAX_BYTES = 2_000_000
DEFAULT_MAX_REDIRECTS = 5
DEFAULT_DEADLINE = 60.0
MAX_ADDRESSES_TRIED = 3          # of the checked addresses of one host, so many black-holed records cannot stretch one hop
MAX_LOOKUPS = 8                  # name lookups that may be waiting for DNS at once; one more is refused with a TIMEOUT
ALLOWED_PORTS = (80, 443)
ALLOWED_METHODS = ("GET", "HEAD")
DROPPED_HEADERS = ("cookie", "authorization", "proxy-authorization", "host", "content-length")
CHUNK = 65536
# sent when a caller passes no User-Agent, so no caller can forget it and an anonymous client is never what a site sees
DEFAULT_USER_AGENT = "smbf-netfetch/1 (read-only fetcher of public pages; no login, no cookies; honest client)"


def _with_user_agent(headers: dict) -> dict:
    if not any(str(k).lower() == "user-agent" and str(v).strip() for k, v in headers.items()):
        headers = {k: v for k, v in headers.items() if str(k).lower() != "user-agent"}
        headers["User-Agent"] = DEFAULT_USER_AGENT
    return headers

_CGNAT_TOP_10_BITS = 0b0110010001           # 100.64.0.0/10, the shared address space: only used to word the refusal


class FetchError(Exception):
    """A transport failure. ``code`` is one of TIMEOUT, DNS, CONNECT, TLS, TOO_MANY_REDIRECTS, BAD_RESPONSE. DNS with ``nxdomain``
    set means the name definitely does not exist."""

    def __init__(self, message: str, code: str = "CONNECT", nxdomain: bool = False):
        super().__init__(message)
        self.code = code
        self.nxdomain = nxdomain


class Refused(FetchError):
    """The address guard refused the destination. Final: never read it as 'no answer'. Its code is REFUSED_BY_GUARD, or BAD_INPUT
    for a redirect target that is not an http or https address, holds credentials or is malformed."""

    def __init__(self, message: str, code: str = "REFUSED_BY_GUARD"):
        super().__init__(message, code)


@dataclass
class Response:
    status: int
    headers: dict
    body: bytes
    url: str
    truncated: bool = False
    redirects: list = field(default_factory=list)


def address_problem(addr: str) -> str | None:
    """Why an address must not be contacted, or None when smbf_net calls it public."""
    try:
        ip = ipaddress.ip_address(str(addr).split("%")[0])
    except ValueError:
        return f"not an IP address: {str(addr)[:60]!r}"
    if smbf_net.ip_is_public(ip):
        return None
    if ip.version == 4 and int(ip) >> 22 == _CGNAT_TOP_10_BITS:
        return f"carrier-grade NAT address {ip}"
    return f"non-public address {ip}"


def input_problem(url) -> str | None:
    """Why a URL is not an address at all: empty, malformed, a host name that cannot be encoded, a scheme other than http and
    https, no host, credentials. A caller answers BAD_INPUT for these, never a guard refusal and never an internal error."""
    if not isinstance(url, str) or not url or len(url) > 2048:
        return "empty or over-long URL"
    if any(ord(c) < 33 or ord(c) == 127 for c in url):
        return "control characters or spaces in the URL"
    try:
        p = urllib.parse.urlsplit(url)
        port = p.port
    except ValueError:
        return "malformed URL"
    if p.scheme not in ("http", "https"):
        return f"scheme {p.scheme or '(none)'!r} is not allowed"
    if not p.hostname:
        return "no host in the URL"
    if p.username is not None or p.password is not None:
        return "credentials in the URL are not allowed"
    try:
        p.hostname.encode("idna")
    except UnicodeError:
        return "the host name cannot be encoded"
    return None


def url_problem(url) -> str | None:
    """String-level checks only (no DNS): ``input_problem`` and the port and local-name rules of the guard."""
    why = input_problem(url)
    if why:
        return why
    p = urllib.parse.urlsplit(url)
    port = p.port
    if port is not None and port not in ALLOWED_PORTS:
        return f"port {port} is not allowed"
    if smbf_net.is_local_name(p.hostname):
        return f"host {p.hostname} is local"
    return None


def _resolve(host: str, port: int) -> list[str]:
    try:
        return smbf_net.resolve(host, port)
    except socket.gaierror as exc:
        raise FetchError(f"DNS failure for {host}: {exc}", "DNS", nxdomain=exc.errno == socket.EAI_NONAME) from None
    except UnicodeError:
        raise FetchError("host name cannot be encoded", "DNS") from None
    except OSError as exc:
        raise FetchError(f"DNS failure for {host}: {type(exc).__name__}", "DNS") from None


_LOOKUP_SLOTS = threading.BoundedSemaphore(MAX_LOOKUPS)


def _lookup(resolve, host: str, port: int, left: float) -> list[str]:
    """Ask DNS for ``host`` and give up after ``left`` seconds. A name lookup cannot be interrupted, so it runs in a thread of its
    own; its slot is given back only when the lookup really ends, so at most MAX_LOOKUPS of them can be waiting at once and one
    more is refused with a TIMEOUT instead of starting yet another thread."""
    if left <= 0:
        raise FetchError("overall deadline reached before the name lookup", "TIMEOUT")
    if not _LOOKUP_SLOTS.acquire(blocking=False):
        raise FetchError("too many name lookups are still waiting for an answer", "TIMEOUT")
    box: list = []

    def work():
        try:
            box.append((True, resolve(host, port)))
        except BaseException as exc:  # noqa: BLE001 - handed to the caller below
            box.append((False, exc))
        finally:
            _LOOKUP_SLOTS.release()
    try:
        t = threading.Thread(target=work, daemon=True)
        t.start()
    except BaseException:
        _LOOKUP_SLOTS.release()
        raise
    t.join(left)
    if not box:
        raise FetchError(f"the name lookup for {host} did not answer within the deadline", "TIMEOUT")
    ok, value = box[0]
    if ok:
        return value
    raise value


def _open(scheme: str, host: str, ip: str, port: int, timeout: float):
    """One connection to an already-checked address (smbf_net checks it again at connect time). SNI and Host stay the host name."""
    if scheme == "https":
        conn = http.client.HTTPSConnection(host, port, timeout=timeout, context=ssl.create_default_context())

        def connect(conn=conn):
            sock = smbf_net.connect_public(ip, port, conn.timeout)
            conn.sock = conn._context.wrap_socket(sock, server_hostname=host)
    else:
        conn = http.client.HTTPConnection(host, port, timeout=timeout)

        def connect(conn=conn):
            conn.sock = smbf_net.connect_public(ip, port, conn.timeout)
    conn.connect = connect
    return conn


def _decode_body(raw: bytes, encoding: str, max_bytes: int) -> tuple[bytes, bool]:
    enc = (encoding or "").lower().strip()
    if enc in ("", "identity"):
        return raw[:max_bytes], len(raw) > max_bytes
    if enc in ("gzip", "x-gzip", "deflate"):
        wbits = 16 + zlib.MAX_WBITS if "gzip" in enc else zlib.MAX_WBITS
        try:
            d = zlib.decompressobj(wbits)
            out = d.decompress(raw, max_bytes + 1)
        except zlib.error:
            raise FetchError("undecodable compressed body", "BAD_RESPONSE") from None
        return out[:max_bytes], len(out) > max_bytes or bool(d.unconsumed_tail)
    raise FetchError(f"unsupported content-encoding {enc!r}", "BAD_RESPONSE")


class _Watchdog:
    """Shuts a connection down when the overall deadline passes, whatever the peer is doing: a server that sends one byte just
    inside every read timeout would otherwise keep a call alive far beyond the deadline. ``fired`` tells the caller why the
    connection broke."""

    def __init__(self, sock, left: float):
        self.fired = threading.Event()
        self._sock = sock
        self._timer = threading.Timer(max(left, 0.0), self._fire)
        self._timer.daemon = True
        self._timer.start()

    def _fire(self) -> None:
        self.fired.set()
        try:
            self._sock.shutdown(socket.SHUT_RDWR)
        except (OSError, ValueError):
            pass

    def cancel(self) -> None:
        self._timer.cancel()


def _shrink(sock, timeout: float, left: float) -> None:
    """Before a blocking call: the socket may wait for the time that is left, never for more than ``timeout``."""
    if left <= 0:
        raise socket.timeout("overall deadline reached")
    if sock is not None:
        sock.settimeout(min(timeout, left))


def _read_body(resp, max_bytes: int, deadline_at: float, clock, host: str, sock=None, timeout: float = DEFAULT_TIMEOUT) -> bytes:
    """Read at most max_bytes + 1 bytes in chunks. Before every read the socket timeout is cut to the time that is left, and
    one read takes what one receive returns, so a slow trickle ends at the overall deadline."""
    read = getattr(resp, "read1", None) or resp.read
    chunks, total = [], 0
    while total <= max_bytes:
        left = deadline_at - clock()
        if left <= 0:
            raise FetchError(f"overall deadline reached while reading {host}", "TIMEOUT")
        if sock is not None and not getattr(resp, "isclosed", lambda: False)():
            sock.settimeout(min(timeout, left))         # a finished response has closed its socket: nothing left to wait for
        chunk = read(min(CHUNK, max_bytes + 1 - total))
        if not chunk:
            break
        chunks.append(chunk)
        total += len(chunk)
    return b"".join(chunks)


def make_fetcher(*, timeout: float = DEFAULT_TIMEOUT, max_bytes: int = DEFAULT_MAX_BYTES,
                 max_redirects: int = DEFAULT_MAX_REDIRECTS, follow_redirects: bool = True,
                 deadline: float = DEFAULT_DEADLINE, clock=time.monotonic, resolver=None, opener=None):
    """Build an ``http_get`` function. ``resolver`` and ``opener`` exist for tests. With ``follow_redirects=False`` a 3xx
    answer is returned as it is (the caller walks the chain and checks every hop itself). The returned function also takes
    ``follow_redirects`` and ``deadline`` (seconds) for one call: a caller that makes several requests for one page passes
    the time that is left, so they all share one deadline. ``http_get.target_check(url)`` says why a URL must not be handed
    to a third party (it resolves the name once, through the same lookup and the same address rules)."""
    resolve = resolver or _resolve
    open_conn = opener or _open
    follow_redirects_default, deadline_default = follow_redirects, deadline

    def http_get(url: str, method: str = "GET", headers: dict | None = None, *, follow_redirects: bool | None = None,
                 deadline: float | None = None) -> Response:
        method = (method or "GET").upper()
        if method not in ALLOWED_METHODS:
            raise Refused(f"method {method} is not allowed (GET and HEAD only)")
        follow = follow_redirects_default if follow_redirects is None else follow_redirects
        hdrs = {k: str(v) for k, v in (headers or {}).items() if k.lower() not in DROPPED_HEADERS}
        hdrs = _with_user_agent(hdrs)
        hdrs.setdefault("Accept-Encoding", "gzip")
        hdrs.setdefault("Connection", "close")
        deadline_at = clock() + (deadline_default if deadline is None else min(deadline, deadline_default))
        current, chain = url, []
        for _hop in range(max_redirects + 1):
            if clock() > deadline_at:
                raise FetchError("overall deadline reached before the next request", "TIMEOUT")
            bad = input_problem(current)
            if bad:
                raise Refused(bad, "BAD_INPUT")          # final like a refusal, but the caller answers BAD_INPUT: the target is not an address
            why = url_problem(current)
            if why:
                raise Refused(why)
            p = urllib.parse.urlsplit(current)
            host = p.hostname.encode("idna").decode("ascii") if not p.hostname.isascii() else p.hostname
            port = p.port or (443 if p.scheme == "https" else 80)
            try:                                  # an IP literal is judged as written, without asking DNS
                addrs = [str(ipaddress.ip_address(host))]
            except ValueError:
                addrs = _lookup(resolve, host, port, deadline_at - clock())
            if not addrs:
                raise FetchError(f"no address for {host}", "DNS")
            for a in addrs:                       # every resolved address must be public
                bad = address_problem(a)
                if bad:
                    raise Refused(f"{host}: {bad}")
            path = urllib.parse.quote(p.path or "/", safe="/%:@!$&'()*+,;=-._~")     # a non-ASCII path (a Polish article title) must not crash the request line
            if p.query:
                path += "?" + urllib.parse.quote(p.query, safe="%:@!$&'()*+,;=-._~/?")
            conn, last_err, sock, dog = None, None, None, None
            for a in addrs[:MAX_ADDRESSES_TRIED]:
                left = deadline_at - clock()
                if left <= 0:
                    raise FetchError(f"overall deadline reached while connecting to {host}", "TIMEOUT")
                try:
                    conn = open_conn(p.scheme, host, a, port, min(timeout, left))     # never more than the time that is left
                    conn.request(method, path, headers=hdrs)
                    sock = getattr(conn, "sock", None)
                    if sock is not None:
                        dog = _Watchdog(sock, deadline_at - clock())
                    _shrink(sock, timeout, deadline_at - clock())
                    resp = conn.getresponse()
                    break
                except PermissionError as exc:    # the connect-time check of smbf_net refused the address
                    last_err = Refused(f"{host}: {exc}")
                except socket.timeout:
                    last_err = FetchError(f"timeout contacting {host}", "TIMEOUT")
                except ssl.SSLError as exc:
                    last_err = FetchError(f"TLS failure for {host}: {str(exc)[:80]}", "TLS")
                except (OSError, http.client.HTTPException) as exc:
                    last_err = FetchError(f"{type(exc).__name__} contacting {host}: {str(exc)[:80]}", "CONNECT")
                if dog is not None:
                    dog.cancel()
                    if dog.fired.is_set():
                        last_err = FetchError(f"overall deadline reached while contacting {host}", "TIMEOUT")
                    dog = None
                if conn is not None:
                    try:
                        conn.close()
                    except Exception:
                        pass
                conn = None
            else:
                raise last_err or FetchError(f"could not connect to {host}", "CONNECT")
            try:
                status = resp.status
                rh = {}
                for k, v in resp.getheaders():
                    k = k.lower()
                    rh[k] = f"{rh[k]}, {v}" if k in rh else v
                if follow and status in (301, 302, 303, 307, 308) and rh.get("location"):
                    nxt = urllib.parse.urljoin(current, rh["location"])
                    if p.scheme == "https" and urllib.parse.urlsplit(nxt).scheme.lower() == "http":
                        raise Refused("refusing https-to-http redirect downgrade")
                    chain.append(current)
                    current = nxt
                    continue
                raw = b"" if method == "HEAD" else _read_body(resp, max_bytes, deadline_at, clock, host, sock, timeout)
                if dog is not None and dog.fired.is_set():       # the connection was shut at the deadline: a short read is not the end of the body
                    raise FetchError(f"overall deadline reached while reading {host}", "TIMEOUT")
            except FetchError:
                raise                      # a refusal or a failure raised in here (the downgrade refusal, the deadline) keeps its type and message
            except (socket.timeout, OSError, http.client.HTTPException) as exc:
                if dog is not None and dog.fired.is_set():
                    raise FetchError(f"overall deadline reached while reading {host}", "TIMEOUT") from None
                if isinstance(exc, socket.timeout):
                    raise FetchError(f"timeout reading {host}", "TIMEOUT") from None
                raise FetchError(f"{type(exc).__name__} reading {host}: {str(exc)[:80]}", "CONNECT") from None
            finally:
                if dog is not None:
                    dog.cancel()
                try:
                    conn.close()
                except Exception:
                    pass
            body, cut = _decode_body(raw[:max_bytes + 1], rh.get("content-encoding", ""), max_bytes)
            return Response(status, rh, body, current, cut or len(raw) > max_bytes, chain)
        raise FetchError("too many redirects", "TOO_MANY_REDIRECTS")

    def target_check(url: str) -> str | None:
        """Why ``url`` must not be handed to a third party (an archive service, a reader proxy), or None. The URL rules and the
        address rules of the fetcher itself; a name is resolved once and every address it has must be public. The check fails
        closed: a lookup that timed out, was refused because too many are waiting, failed temporarily or returned no address
        cannot be judged and refuses. The one failure that does not refuse is a definite "this name does not exist" (a site that
        is gone is what an archive is for); such a URL is never fetched directly."""
        why = url_problem(url)
        if why:
            return why
        p = urllib.parse.urlsplit(url)
        host = p.hostname.encode("idna").decode("ascii") if not p.hostname.isascii() else p.hostname
        try:
            addrs = [str(ipaddress.ip_address(host))]
        except ValueError:
            try:
                addrs = _lookup(resolve, host, p.port or (443 if p.scheme == "https" else 80), deadline_default)
            except FetchError as exc:
                if exc.code == "DNS" and exc.nxdomain:
                    return None
                return f"{host}: the name could not be checked: {exc}"
            except socket.gaierror as exc:                     # a resolver that raises the system error itself
                if exc.errno == socket.EAI_NONAME:
                    return None
                return f"{host}: the name could not be checked: {exc}"
            except (OSError, UnicodeError):
                return f"{host}: the name could not be checked"
            if not addrs:
                return f"{host}: the name has no address to check"
        for a in addrs:
            bad = address_problem(a)
            if bad:
                return f"{host}: {bad}"
        return None

    http_get.target_check = target_check
    return http_get


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _loopback_opener(addrs: list[str]):
    """An opener whose connections go to one of the loopback addresses that were checked, never to a name looked up again."""
    def connect(host, port, timeout):
        last = None
        for ip in addrs:
            try:
                return socket.create_connection((ip, port), timeout)
            except OSError as exc:
                last = exc
        raise last or OSError(f"cannot connect to {host}")

    class _Plain(http.client.HTTPConnection):
        def connect(self):
            self.sock = connect(self.host, self.port, self.timeout)

    class _Secure(http.client.HTTPSConnection):
        def connect(self):
            self.sock = self._context.wrap_socket(connect(self.host, self.port, self.timeout), server_hostname=self.host)

    class _PlainHandler(urllib.request.HTTPHandler):
        def http_open(self, req):
            return self.do_open(_Plain, req)

    class _SecureHandler(urllib.request.HTTPSHandler):
        def https_open(self, req):
            return self.do_open(_Secure, req, context=self._context)
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), _PlainHandler, _SecureHandler, _NoRedirect)


def user_instance_get(url: str, headers: dict | None = None, timeout: float = DEFAULT_TIMEOUT, max_bytes: int = DEFAULT_MAX_BYTES) -> Response:
    """One GET to an address the USER configured (a self-hosted search instance on their own machine). The target must be
    the name localhost or a loopback address, and a name must resolve to loopback addresses only; this function refuses
    anything else itself, so no caller can reach another host with it. Not otherwise address-checked, because the user's
    own machine is the point; so it is for no other use: the URL must come from the user's environment, never from a page,
    a result or a model. http and https only, no credentials in the URL, no proxy, no redirects, capped body, and the
    caller's Cookie, Authorization and Proxy-Authorization headers are dropped like in the guarded fetcher."""
    try:
        p = urllib.parse.urlsplit(url)
        port = p.port
    except ValueError:
        raise Refused("the instance URL is malformed") from None
    if p.scheme not in ("http", "https") or not p.hostname:
        raise Refused("the instance URL must be an http or https address")
    if p.username is not None or p.password is not None:
        raise Refused("credentials in the instance URL are not allowed")
    addrs = smbf_net.loopback_addresses(p.hostname, port or (443 if p.scheme == "https" else 80))
    if not addrs:
        raise Refused(f"{p.hostname}: the unguarded instance fetch only goes to localhost or a loopback address")
    sent = {k: v for k, v in (headers or {}).items() if str(k).lower() not in ("cookie", "authorization", "proxy-authorization", "content-length")}
    op = _loopback_opener(addrs)
    req = urllib.request.Request(url, headers={**_with_user_agent(sent), "Accept-Encoding": "identity"})
    try:
        with op.open(req, timeout=timeout) as r:
            raw = r.read(max_bytes + 1)
            return Response(r.status, {k.lower(): v for k, v in r.headers.items()}, raw[:max_bytes], url, len(raw) > max_bytes)
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read(2000)
        finally:
            exc.close()
        return Response(exc.code, {k.lower(): v for k, v in (exc.headers or {}).items()}, body, url)
    except (OSError, ValueError, http.client.HTTPException) as exc:
        raise FetchError(f"{type(exc).__name__}: {str(exc)[:120]}") from None
