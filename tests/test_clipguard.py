"""--clip: yt-dlp follows redirects and embedded URLs itself, so every connection it makes goes through the host guard."""
import socket
import threading

import smbf_clipguard as CG
import smbf_media as ME

REAL_CONNECT = socket.socket.connect  # conftest blocks connect for every test; the proxy tests talk to loopback only


def _connect_via(proxy_url, target):
    """What yt-dlp does for an https URL: CONNECT host:port through the proxy. Returns (status line, socket)."""
    host, port = proxy_url.rsplit("//", 1)[1].split(":")
    s = socket.socket()
    s.settimeout(10)
    s.connect((host, int(port)))
    s.sendall(f"CONNECT {target} HTTP/1.1\r\nHost: {target}\r\n\r\n".encode("ascii"))
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = s.recv(4096)
        if not chunk:
            break
        data += chunk
    return data.split(b"\r\n", 1)[0].decode("latin-1"), s


def _public(host, port):
    return [(2, 1, 6, "", ("93.184.216.34", 0))]


def test_a_tunnel_to_a_public_host_is_checked_pinned_and_carries_bytes(monkeypatch):
    monkeypatch.setattr(socket.socket, "connect", REAL_CONNECT)
    a, b = socket.socketpair()
    connected = []

    def echo():
        data = b.recv(16)
        b.sendall(b"pong:" + data)
        b.close()
    threading.Thread(target=echo, daemon=True).start()

    def connector(addr, timeout, source):
        connected.append(addr)
        return a
    with CG.GuardedProxy(resolver=_public, connector=connector) as g:
        status, s = _connect_via(g.url, "cdn.example.com:443")
        assert " 200 " in status
        s.sendall(b"ping")
        assert s.recv(32) == b"pong:ping"
        s.close()
    assert connected == [("93.184.216.34", 443)] and g.allowed == ["cdn.example.com:443"]


def test_a_redirect_to_an_internal_address_is_refused_at_the_next_hop(monkeypatch):
    """The first host is public; the redirect target is not. The proxy sees the second CONNECT and says no."""
    monkeypatch.setattr(socket.socket, "connect", REAL_CONNECT)
    with CG.GuardedProxy(resolver=_public, connector=lambda *a: (_ for _ in ()).throw(AssertionError("must not connect"))) as g:
        for target in ("169.254.169.254:443", "127.0.0.1:443", "100.64.0.1:443", "[64:ff9b::7f00:1]:443", "localhost:443"):
            status, s = _connect_via(g.url, target)
            assert " 403 " in status, target
            s.close()
    # a name that resolves to an internal address
    internal = CG.GuardedProxy(resolver=lambda h, p: [(2, 1, 6, "", ("10.0.0.9", 0))],
                               connector=lambda *a: (_ for _ in ()).throw(AssertionError("must not connect")))
    with internal as g2:
        status, s = _connect_via(g2.url, "metadata.example.com:443")
        assert " 403 " in status
        s.close()
    assert g2.refused and "non-public" in g2.refused[0]


def test_plain_http_and_odd_ports_are_refused(monkeypatch):
    monkeypatch.setattr(socket.socket, "connect", REAL_CONNECT)
    with CG.GuardedProxy(resolver=_public, connector=lambda *a: (_ for _ in ()).throw(AssertionError("must not connect"))) as g:
        status, s = _connect_via(g.url, "cdn.example.com:22")
        assert " 403 " in status
        s.close()
        host, port = g.url.rsplit("//", 1)[1].split(":")
        s = socket.socket()
        s.settimeout(10)
        s.connect((host, int(port)))
        s.sendall(b"GET http://cdn.example.com/v.mp4 HTTP/1.1\r\nHost: cdn.example.com\r\n\r\n")
        assert b" 403 " in s.recv(512).split(b"\r\n", 1)[0]
        s.close()


def test_download_clip_runs_yt_dlp_through_the_guard_and_reports_a_refused_hop(monkeypatch, tmp_path):
    """yt-dlp is replaced by a function that behaves like a redirect to an internal host: it asks the proxy to CONNECT there."""
    monkeypatch.setattr(socket.socket, "connect", REAL_CONNECT)
    monkeypatch.setattr(ME, "find_tool", lambda name: "/fake/yt-dlp")
    seen = {}

    def run(cmd, timeout=60, env=None, cwd=None):
        cmd = list(map(str, cmd))
        seen["cmd"] = cmd
        proxy = cmd[cmd.index("--proxy") + 1]
        status, s = _connect_via(proxy, "169.254.169.254:443")
        s.close()
        assert " 403 " in status
        return 1, "", "ERROR: unable to download video data"
    r = ME.download_clip("https://video.example.com/v/1", tmp_path, run=run, host_check=lambda h: (True, ""),
                         resolver=_public, connector=lambda *a: (_ for _ in ()).throw(AssertionError("must not connect")))
    assert r["status"] == "REFUSED" and r["refused_by_guard"] and "169.254.169.254" in r["refused_by_guard"][0]
    assert "--proxy" in seen["cmd"] and seen["cmd"][seen["cmd"].index("--proxy") + 1].startswith("http://127.0.0.1:")
    assert "--ignore-config" in seen["cmd"]


def test_the_proxy_is_closed_after_the_download(monkeypatch, tmp_path):
    monkeypatch.setattr(socket.socket, "connect", REAL_CONNECT)
    monkeypatch.setattr(ME, "find_tool", lambda name: "/fake/yt-dlp")
    urls = []

    def run(cmd, timeout=60, env=None, cwd=None):
        urls.append(list(map(str, cmd))[list(map(str, cmd)).index("--proxy") + 1])
        return 1, "", "ERROR: nope"
    ME.download_clip("https://video.example.com/v/2", tmp_path, run=run, host_check=lambda h: (True, ""))
    host, port = urls[0].rsplit("//", 1)[1].split(":")
    s = socket.socket()
    s.settimeout(3)
    try:
        s.connect((host, int(port)))
        connected = True
    except OSError:
        connected = False
    finally:
        s.close()
    assert connected is False


def test_non_ascii_and_huge_digit_ports_reply_403_without_crashing(monkeypatch):
    monkeypatch.setattr(socket.socket, "connect", REAL_CONNECT)
    with CG.GuardedProxy(resolver=_public, connector=lambda *a: (_ for _ in ()).throw(AssertionError("must not connect"))) as g:
        host, port = g.url.rsplit("//", 1)[1].split(":")
        for raw_port in (b"\xb2", b"4" * 5000):
            s = socket.socket()
            s.settimeout(10)
            try:
                s.connect((host, int(port)))
                s.sendall(b"CONNECT cdn.example.com:" + raw_port + b" HTTP/1.1\r\nHost: cdn.example.com\r\n\r\n")
                status = s.recv(512).split(b"\r\n", 1)[0]
            finally:
                s.close()
            assert b" 403 " in status, raw_port[:16]
    assert len(g.refused) == 2


def test_download_clip_refuses_and_deletes_files_even_when_yt_dlp_exits_zero(monkeypatch, tmp_path):
    """If yt-dlp exits 0 and writes files after the proxy refused another hop (e.g. a subtitle), delete them and return REFUSED."""
    monkeypatch.setattr(socket.socket, "connect", REAL_CONNECT)
    monkeypatch.setattr(ME, "find_tool", lambda name: "/fake/yt-dlp")
    keep = tmp_path / "keep.txt"
    keep.write_text("unrelated", encoding="utf-8")
    clip = tmp_path / "vid.mp4"
    sub = tmp_path / "vid.en.vtt"

    def run(cmd, timeout=60, env=None, cwd=None):
        cmd = list(map(str, cmd))
        proxy = cmd[cmd.index("--proxy") + 1]
        status, s = _connect_via(proxy, "169.254.169.254:443")
        s.close()
        assert " 403 " in status
        clip.write_bytes(b"video")
        sub.write_text("WEBVTT", encoding="utf-8")
        return 0, str(clip) + "\n", ""
    r = ME.download_clip("https://video.example.com/v/3", tmp_path, run=run, host_check=lambda h: (True, ""),
                         resolver=_public, connector=lambda *a: (_ for _ in ()).throw(AssertionError("must not connect")))
    assert r["status"] == "REFUSED" and r["refused_by_guard"] and "169.254.169.254" in r["refused_by_guard"][0]
    assert not clip.exists() and not sub.exists() and keep.exists()
