"""smbf_clipguard - a small local proxy that gives yt-dlp the same host guard as the plain fetch.

`check --clip` hands a link to yt-dlp, which follows redirects, reads playlists and manifests and downloads media on its
own, so checking the first host is not enough: any later hop (an open redirect on a platform, an embedded URL, a media
manifest) could point at an internal address. This module starts an HTTP proxy on 127.0.0.1 (an ephemeral port, this
process only) and `smbf_media.download_clip` passes it to yt-dlp with `--proxy`. Every connection yt-dlp makes then goes
through `smbf_net.connect_public`: the host name is resolved once, every answer must be a public address, and the proxy
connects to that checked address, so redirects, embedded URLs and DNS rebinding are all covered.

What it accepts: CONNECT to ports 80, 443, 8080 and 8443 (all HTTPS media and API traffic; TLS runs between yt-dlp and the
site, the proxy only carries bytes). What it refuses with 403: plain http requests sent through the proxy (so a clip served
over http:// is not downloaded), every other port, every non-public address. Standard library only.
"""
from __future__ import annotations

import socket
import socketserver
import threading

import smbf_net

ALLOWED_PORTS = (80, 443, 8080, 8443)
MAX_HEADER = 65536
IDLE_TIMEOUT = 120


def _reply(sock, code, text):
    body = f"{text}\n".encode("utf-8")
    sock.sendall(f"HTTP/1.1 {code} {text[:40]}\r\nContent-Type: text/plain\r\nContent-Length: {len(body)}\r\n"
                 f"Connection: close\r\n\r\n".encode("ascii", "replace") + body)


def _pipe(src, dst):
    try:
        while True:
            data = src.recv(65536)
            if not data:
                break
            dst.sendall(data)
    except OSError:
        pass
    finally:
        for s in (src, dst):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


class _Handler(socketserver.BaseRequestHandler):
    def handle(self):
        server = self.server
        client = self.request
        client.settimeout(IDLE_TIMEOUT)
        buf = b""
        try:
            while b"\r\n\r\n" not in buf and len(buf) < MAX_HEADER:
                chunk = client.recv(4096)
                if not chunk:
                    return
                buf += chunk
            line = buf.split(b"\r\n", 1)[0].decode("latin-1")
            parts = line.split()
            if len(parts) != 3 or parts[0].upper() != "CONNECT":
                server.refused.append(f"not CONNECT: {line[:80]}")
                return _reply(client, 403, "only HTTPS tunnels are allowed through the SMBF clip guard")
            host, _, port_s = parts[1].rpartition(":")
            try:
                port = int(port_s) if port_s.isascii() and port_s.isdigit() else -1
            except ValueError:
                port = -1
            if port not in ALLOWED_PORTS:
                server.refused.append(f"port: {parts[1][:80]}")
                return _reply(client, 403, "port not allowed")
            try:
                upstream = smbf_net.connect_public(host, port, 30, resolver=server.resolver, connector=server.connector)
            except PermissionError as e:
                server.refused.append(f"{host}: {e}")
                return _reply(client, 403, "refused: " + str(e)[:120])
            except OSError:
                return _reply(client, 502, "cannot connect")
            server.allowed.append(f"{host}:{port_s}")
            try:
                upstream.settimeout(IDLE_TIMEOUT)
                client.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                rest = buf.split(b"\r\n\r\n", 1)[1]
                if rest:
                    upstream.sendall(rest)
                t = threading.Thread(target=_pipe, args=(client, upstream), daemon=True)
                t.start()
                _pipe(upstream, client)
                t.join(5)
            finally:
                upstream.close()
        except OSError:
            pass


class GuardedProxy:
    """Context manager: `with GuardedProxy() as p:` then pass `p.url` to yt-dlp as --proxy."""

    def __init__(self, resolver=None, connector=None):
        self.resolver, self.connector = resolver, connector
        self.refused, self.allowed = [], []
        self._srv = None
        self._thread = None

    def __enter__(self):
        srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), _Handler)
        srv.daemon_threads = True
        srv.resolver, srv.connector, srv.refused, srv.allowed = self.resolver, self.connector, self.refused, self.allowed
        self._srv = srv
        self._thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
        self._thread.start()
        return self

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self._srv.server_address[1]}"

    def __exit__(self, *exc):
        self._srv.shutdown()
        self._srv.server_close()
        self._thread.join(5)
        return False
