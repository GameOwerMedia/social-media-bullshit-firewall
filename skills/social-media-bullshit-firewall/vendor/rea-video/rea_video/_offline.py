# SMBF NOTICE (Apache-2.0 section 4b): modified from rea-video 70a0d5e by the SMBF authors on 2026-12-09: NEW file (not upstream): the offline gate. See ../MODIFICATIONS.md.
"""Offline gate added by SMBF. Everything in this vendored copy is offline by default.

Anything that sends footage out or costs money (a VLM or Gemini request, an --env-file, a model download on first use)
raises OnlineBlocked unless the environment variable SMBF_TEARDOWN_ALLOW_ONLINE is 1. SMBF sets it only when the user
passes --teardown-allow-online, and that needs the owner's yes for the specific job.
"""
from __future__ import annotations

import os

ENV = "SMBF_TEARDOWN_ALLOW_ONLINE"


class OnlineBlocked(RuntimeError):
    pass


def allowed() -> bool:
    return os.environ.get(ENV) == "1"


def require_online(what: str) -> None:
    if not allowed():
        raise OnlineBlocked(f"blocked (offline module): {what}. It needs --teardown-allow-online and the owner's yes for this job.")


def require_online_cli(what: str) -> None:
    if not allowed():
        raise SystemExit(f"rea-video (SMBF module): blocked: {what}. It needs --teardown-allow-online and the owner's yes for this job.")
