import shutil
import types

import pytest

import smbf_handles as H

EMAIL = "someone" + chr(64) + "example.invalid"


def _fake_runner(fx, calls):
    def run(cmd, timeout):
        calls.append(cmd)
        outdir = cmd[cmd.index("--folderoutput") + 1]
        shutil.copy(fx / "maigret" / "report_fictional_handle_simple.json", outdir)
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")
    return run


def test_opt_in_is_required(tmp_path):
    with pytest.raises(H.Refused, match="opt-in"):
        H.lookup("fictional_handle", public_confirmed=True, runner=lambda c, t: None, workdir=tmp_path)


def test_public_confirmation_is_required(tmp_path):
    with pytest.raises(H.Refused, match="public"):
        H.lookup("fictional_handle", opt_in=True, runner=lambda c, t: None, workdir=tmp_path)


@pytest.mark.parametrize("bad,why", [(EMAIL, "email"), ("+48 600 100 200", "phone"), ("Jan Kowalski", "name"), ("a;rm", "valid handle")])
def test_only_handles(bad, why):
    with pytest.raises(H.Refused, match=why):
        H.check_handle(bad)


def test_env_opt_in(monkeypatch, fx, tmp_path):
    monkeypatch.setenv("SMBF_HANDLES", "1")
    calls = []
    res = H.lookup("@fictional_handle", public_confirmed=True, runner=_fake_runner(fx, calls), workdir=tmp_path, maigret="maigret.cmd")
    assert res["status"] == "OK" and res["handle"] == "fictional_handle"


def test_lookup_keeps_only_site_and_url(fx, tmp_path):
    calls = []
    res = H.lookup("fictional_handle", opt_in=True, public_confirmed=True, runner=_fake_runner(fx, calls),
                   workdir=tmp_path, maigret="maigret.cmd", sites=["GitHub"])
    assert res["sites_found"] == [{"site": "ForumExample", "url": "https://forum.example/u/fictional_handle"},
                                  {"site": "GitHub", "url": "https://github.example/fictional_handle"}]
    assert "Fictional Person" not in str(res)
    assert res["opt_in"] is True and res["public"] is True
    cmd = calls[0]
    assert cmd[0].endswith("maigret.cmd") and cmd[1] == "fictional_handle"
    assert not set(cmd) & H.REFUSED_ARGS
    assert ["--site", "GitHub"] == cmd[cmd.index("--site"):cmd.index("--site") + 2]


def test_tool_missing(tmp_path):
    res = H.lookup("fictional_handle", opt_in=True, public_confirmed=True, maigret=str(tmp_path / "nope.cmd"))
    assert res["status"] == "TOOL_MISSING"


def test_refused_maigret_options_raise_a_real_error_not_an_assert(tmp_path):
    """An assert vanishes under python -O; the refusal must not."""
    import pytest
    with pytest.raises(H.Refused):
        H.build_command("fictional_handle", tmp_path, sites=["--ai"], maigret="maigret")
    cmd = H.build_command("fictional_handle", tmp_path, sites=["GitHub"], maigret="maigret")
    assert "--site" in cmd and "--ai" not in cmd
