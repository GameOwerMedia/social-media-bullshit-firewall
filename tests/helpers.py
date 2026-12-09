import copy
import json
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def valid_report():
    return copy.deepcopy(load("report_valid.json"))


class FakeWeb:
    """A fake opener: {url: (status, headers, body)}; records every call."""

    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def __call__(self, url, method="GET"):
        self.calls.append((method, url))
        if url not in self.routes:
            return 404, {"content-type": "text/plain"}, b"not found"
        status, headers, body = self.routes[url]
        return status, headers, body.encode("utf-8") if isinstance(body, str) else body


def allow_all(host):
    return True, ""
