import datetime as dt
import json

import smbf_domains as D
from helpers import FakeWeb, allow_all


def _web(fx):
    return FakeWeb({
        "https://example.com/flood?utm_source=x": (301, {"Location": "https://landing.example.net/flood"}, ""),
        "https://landing.example.net/flood": (200, {"content-type": "text/html"}, ""),
        "https://rdap.org/domain/example.com": (302, {"Location": "https://rdap.registry.example/domain/example.com"}, ""),
        "https://rdap.registry.example/domain/example.com": (200, {"content-type": "application/rdap+json"}, (fx / "rdap_domain.json").read_text(encoding="utf-8")),
        "https://rdap.org/ip/192.0.2.10": (200, {"content-type": "application/rdap+json"}, (fx / "rdap_ip.json").read_text(encoding="utf-8")),
    })


def resolver(host, port):
    return [(2, 1, 6, "", ("192.0.2.10", 0)), (10, 1, 6, "", ("2001:db8::10", 0, 0, 0))]


def test_registrable_and_links():
    assert D.registrable("a.b.example.com") == "example.com"
    assert D.registrable("news.example.com.pl") == "example.com.pl"
    text = "See https://example.com/flood?utm_source=x and https://x.com/acct/status/1 and https://youtu.be/abc."
    assert D.links_in(text) == ["https://example.com/flood?utm_source=x"]


def test_parse_rdap(fx):
    d = D.parse_rdap_domain(json.loads((fx / "rdap_domain.json").read_text(encoding="utf-8")))
    assert d["registrar"] == "Fictional Registrar Ltd"
    assert d["registered"].startswith("2026-11-30")
    assert d["nameservers"] == ["ns1.fictional-dns.example", "ns2.fictional-dns.example"]
    ip = D.parse_rdap_ip(json.loads((fx / "rdap_ip.json").read_text(encoding="utf-8")))
    assert ip["asn"] == "AS64500" and ip["org"] == "Fictional Hosting Inc." and ip["network"] == "FICTIONAL-NET"


def test_dns_lookup_with_fake_resolver():
    assert D.dns_lookup("example.com", resolver) == {"a": ["192.0.2.10"], "aaaa": ["2001:db8::10"]}


def test_analyze_covers_rdap_dns_hosting_redirects(fx):
    web = _web(fx)
    out = D.analyze("https://example.com/flood?utm_source=x", fetch=web, resolver=resolver, host_check=allow_all,
                    today=dt.date(2026, 12, 9), max_ips=1)
    assert out["domain"] == "example.com"
    assert [h["status"] for h in out["redirects"]] == [301, 200]
    assert "redirects to another domain: example.net" in out["flags"]
    assert out["rdap"]["registrar"] == "Fictional Registrar Ltd"
    assert out["rdap"]["age_days"] == 9 and "domain registered 9 days ago" in out["flags"]
    assert out["dns"]["a"] == ["192.0.2.10"]
    assert out["hosting"][0]["asn"] == "AS64500"
    assert "not public" in out["note"] and "does not try to obtain it" in out["note"]
    assert ("HEAD", "https://example.com/flood?utm_source=x") in web.calls


def test_never_collects_poster_ip(fx):
    out = D.analyze("example.com", fetch=_web(fx), resolver=resolver, host_check=allow_all)
    keys = json.dumps(out)
    assert "poster_ip" not in keys and "author_ip" not in keys


def test_private_target_is_refused():
    out = D.analyze("http://127.0.0.1/x", fetch=FakeWeb({}), resolver=resolver)
    assert out["error"].startswith("refused")


def test_shortener_flag(fx):
    web = FakeWeb({"https://bit.ly/x1": (301, {"Location": "https://example.com/flood?utm_source=x"}, ""),
                   **_web(fx).routes})
    def no_whois(addr, timeout=15):
        raise OSError("offline")
    out = D.analyze("https://bit.ly/x1", fetch=web, resolver=resolver, host_check=allow_all, whois_connect=no_whois)
    assert any("shortener" in f for f in out["flags"])


class _Sock:
    """A fake port-43 connection: records the query, answers from a canned text."""

    def __init__(self, answers, log):
        self.answers, self.log, self.buf = answers, log, b""

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def sendall(self, data):
        self.log.append(data.decode("ascii").strip())
        self.buf = self.answers[self.log[-1] if self.log[-1] in self.answers else "iana"].encode()

    def recv(self, n):
        out, self.buf = self.buf[:n], self.buf[n:]
        return out


def _connect(fx, log, domain="example.test"):
    answers = {"iana": (fx / "whois_iana.txt").read_text(encoding="utf-8"), domain: (fx / "whois_domain.txt").read_text(encoding="utf-8")}
    seen_hosts = []

    def connect(addr, timeout=15):
        seen_hosts.append(addr)
        return _Sock(answers, log)
    connect.hosts = seen_hosts
    return connect


def test_parse_whois_keeps_registration_facts_but_not_personal_data(fx):
    d = D.parse_whois((fx / "whois_domain.txt").read_text(encoding="utf-8"))
    assert d["registrar"] == "Fictional Registrar Ltd" and d["registered"].startswith("2026-11-30")
    assert d["nameservers"] == ["ns1.example.test", "ns2.example.test"]
    assert "Invented Person" not in json.dumps(d) and "registrant" not in json.dumps(d).lower()


def test_whois_fallback_asks_iana_then_the_registry(fx):
    log = []
    connect = _connect(fx, log)
    out = D.whois_lookup("example.test", connect, allow_all)
    assert out["registrar"] == "Fictional Registrar Ltd" and out["source"] == "whois whois.nic.example"
    assert log == ["test", "example.test"]
    assert [h[1] for h in connect.hosts] == [43, 43] and connect.hosts[0][0] == "whois.iana.org"


def test_whois_refuses_a_private_registry_host(fx):
    log = []
    out = D.whois_lookup("example.test", _connect(fx, log), lambda h: (False, "private host"))
    assert "refused WHOIS server" in out["error"] and log == ["test"]


def test_whois_network_error_is_reported_not_raised():
    def connect(addr, timeout=15):
        raise OSError("down")
    assert D.whois_lookup("example.test", connect, allow_all)["error"].startswith("whois failed")


def test_analyze_uses_whois_when_rdap_has_no_answer(fx):
    web = FakeWeb({"https://example.test/p": (200, {"content-type": "text/html"}, "")})
    log = []
    out = D.analyze("https://example.test/p", fetch=web, resolver=resolver, host_check=allow_all, today=dt.date(2026, 12, 9),
                    max_ips=0, whois_connect=_connect(fx, log))
    assert out["rdap"].get("error") and out["whois"]["registrar"] == "Fictional Registrar Ltd"
    assert out["whois"]["age_days"] == 9 and "domain registered 9 days ago" in out["flags"]
