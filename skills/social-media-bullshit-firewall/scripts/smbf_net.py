"""smbf_net - the one network guard: which addresses are public, and a connection that cannot be redirected.

Two jobs, standard library only (the stealth worker imports this file too):

1. `ip_is_public` / `host_is_public`: an address counts as public only when `ipaddress.is_global` says so AND it is
   none of the forms that `is_global` lets through: the shared address space 100.64.0.0/10 (CGNAT), the deprecated 6to4
   relay 192.88.99.0/24, 192.0.0.0/24, multicast, site-local fec0::/10, and every IPv6 form that wraps an IPv4 address
   (IPv4-mapped ::ffff:a.b.c.d, IPv4-compatible ::a.b.c.d, NAT64 64:ff9b::/96 and 64:ff9b:1::/48, 6to4 2002::/16, Teredo
   2001::/32). A wrapped address is judged by the IPv4 address inside it.

2. `connect_public`: resolve the host name ONCE, refuse it when any answer is not public, and connect to one of the
   addresses that were just checked. The name is never resolved a second time, so a DNS answer that changes between the
   check and the connect (DNS rebinding) cannot send the request to an internal host. `PinnedHTTPHandler` and
   `PinnedHTTPSHandler` use it for urllib; TLS still verifies the certificate against the host name.

Environment proxies (HTTP_PROXY and friends) are not used by these handlers: a proxy would resolve the host itself and
the guard could not see the connection.
"""
from __future__ import annotations

import http.client
import ipaddress
import socket
import urllib.request

_EXTRA_BLOCKED = tuple(ipaddress.ip_network(n) for n in (
    "100.64.0.0/10", "192.88.99.0/24", "192.0.0.0/24", "198.18.0.0/15", "240.0.0.0/4",
    "fec0::/10", "2001::/32", "2002::/16", "64:ff9b:1::/48"))
_NAT64 = ipaddress.ip_network("64:ff9b::/96")
_LOCAL_SUFFIXES = (".localhost", ".local", ".internal", ".lan")

# test hooks: replace to inject a fake DNS answer or a fake socket; None means the real one
RESOLVER = None
CONNECTOR = None


def _embedded_v4(ip):
    """The IPv4 address wrapped inside an IPv6 one, or None."""
    if isinstance(ip, ipaddress.IPv4Address):
        return None
    if ip.ipv4_mapped is not None:
        return ip.ipv4_mapped
    packed = ip.packed
    if packed[:12] == bytes(12) or ip in _NAT64:  # ::a.b.c.d (IPv4-compatible) and 64:ff9b::a.b.c.d
        return ipaddress.IPv4Address(packed[12:])
    return None


def ip_is_public(ip) -> bool:
    """True only for an address that is globally routable and not one of the forms that merely look global."""
    if isinstance(ip, str):
        ip = ipaddress.ip_address(ip.split("%")[0])
    inner = _embedded_v4(ip)
    if inner is not None:
        return ip_is_public(inner)
    if not ip.is_global or ip.is_multicast or ip.is_unspecified or ip.is_reserved or ip.is_loopback or ip.is_link_local:
        return False
    return not any(ip in net for net in _EXTRA_BLOCKED if net.version == ip.version)


def _local_name(host: str) -> bool:
    return not host or host == "localhost" or host.endswith(_LOCAL_SUFFIXES)


def _answers(host, port, resolver=None):
    infos = (resolver or RESOLVER or socket.getaddrinfo)(host, port)
    out, seen = [], set()
    for info in infos:
        try:
            ip = ipaddress.ip_address(str(info[4][0]).split("%")[0])
        except (ValueError, IndexError, TypeError):
            continue
        if ip not in seen:
            seen.add(ip)
            out.append(ip)
    return out


def is_local_name(host) -> bool:
    """True for a host name that can only mean this machine or its own network (localhost, .local, .internal, .lan)."""
    return _local_name((host or "").strip("[]").lower().rstrip("."))


def resolve(host, port=None, resolver=None):
    """The addresses a host name resolves to, as text, de-duplicated; an address literal is returned as it is.
    Resolution goes through the RESOLVER hook when a test has set one. Raises OSError when the name does not resolve."""
    host = (host or "").strip("[]").rstrip(".")
    try:
        return [str(ipaddress.ip_address(host.split("%")[0]))]
    except ValueError:
        return [str(ip) for ip in _answers(host, port, resolver)]


def loopback_addresses(host, port=None, resolver=None):
    """The loopback addresses of host, or [] when host is not strictly this machine. Only the name localhost and loopback
    address literals qualify, and a name must resolve to loopback addresses ONLY (a name that also answers with any other
    address is refused). Used for the one opt-in exception of a search instance on the user's own machine."""
    h = (host or "").strip("[]").lower().rstrip(".")
    try:
        ip = ipaddress.ip_address(h.split("%")[0])
        return [str(ip)] if ip.is_loopback else []
    except ValueError:
        pass
    if h != "localhost":
        return []
    try:
        ips = _answers(h, port, resolver)
    except (OSError, UnicodeError):
        return []
    if not ips or not all(ip.is_loopback for ip in ips):
        return []
    return [str(ip) for ip in ips]


def host_is_public(host, resolver=None):
    """(True, "") when every address of host is public, else (False, reason). Resolves a name once for the check."""
    host = (host or "").strip("[]").lower().rstrip(".") if host else ""
    if _local_name(host):
        return False, f"host {host or '?'} is local"
    try:
        ips = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            ips = _answers(host, None, resolver)
        except (OSError, UnicodeError) as e:
            return False, f"cannot resolve {host}: {type(e).__name__}"
        if not ips:
            return False, f"no address for {host}"
    for ip in ips:
        if not ip_is_public(ip):
            return False, f"{host} is or resolves to a non-public address"
    return True, ""


def connect_public(host, port, timeout=20, *, resolver=None, connector=None, source_address=None):
    """Resolve once, check every answer, connect to the checked addresses. PermissionError for a non-public host."""
    host = (host or "").strip("[]").rstrip(".")
    if _local_name(host.lower()):
        raise PermissionError(f"host {host or '?'} is local")
    try:
        ips = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            ips = _answers(host, port, resolver)
        except UnicodeError as e:
            raise PermissionError(f"cannot resolve {host}: {type(e).__name__}") from e
    if not ips:
        raise PermissionError(f"no address for {host}")
    for ip in ips:
        if not ip_is_public(ip):
            raise PermissionError(f"{host} is or resolves to a non-public address")
    connect = connector or CONNECTOR or socket.create_connection
    last = None
    for ip in ips:  # only addresses that passed the check above
        try:
            return connect((str(ip), int(port)), timeout, source_address)
        except OSError as e:
            last = e
    raise last or OSError(f"cannot connect to {host}")


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def connect(self):
        self.sock = connect_public(self.host, self.port, self.timeout, source_address=self.source_address)


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def connect(self):
        sock = connect_public(self.host, self.port, self.timeout, source_address=self.source_address)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


class PinnedHTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_PinnedHTTPConnection, req)


class PinnedHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_PinnedHTTPSConnection, req, context=self._context)


def pinned_opener(*extra_handlers):
    """A urllib opener whose connections only go to addresses that were checked at connect time. No proxies."""
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), PinnedHTTPHandler, PinnedHTTPSHandler, *extra_handlers)
