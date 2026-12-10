"""The vendored engine (rea-video) really runs, offline, on a tiny stored video.

The normal test run does not have numpy, OpenCV and onnxruntime, so every other teardown test mocks the engine. This one
runs it for real: CI sets SMBF_CI_ENGINE_PYTHON to a virtualenv built from requirements-teardown.txt and needs ffmpeg on PATH.
Elsewhere it is skipped and says why. It uses the light switches of the engine (no OCR, speech, stems or VLM) so it takes
seconds, not the many minutes a full teardown takes; what it does not cover is listed in the README ("Tests").
"""
import os
import shutil
from pathlib import Path

import pytest

import smbf_proc
import smbf_schema as S
import smbf_teardown as TD

FIXTURE = Path(__file__).parent / "fixtures" / "teardown" / "two-scenes-4s.mp4"
PY = os.environ.get("SMBF_CI_ENGINE_PYTHON", "")

pytestmark = pytest.mark.skipif(not PY or not Path(PY).is_file() or not shutil.which("ffmpeg"),
                                reason="set SMBF_CI_ENGINE_PYTHON to a teardown venv python and put ffmpeg on PATH to run the engine for real")

LIGHT = ["--no-asr", "--no-speakers", "--no-stems", "--no-vlm", "--no-ocr", "--no-packaging", "--no-whole", "--no-moments"]


@pytest.fixture(scope="module")
def package(tmp_path_factory):
    """One real run of the engine for the whole module (the slow part): the package folder it writes."""
    base = tmp_path_factory.mktemp("engine")
    (base / "home").mkdir()
    (base / "models").mkdir()  # empty on purpose: no model file, and the offline gate forbids a download
    env = TD.build_env(False, {**os.environ, "SMBF_TEARDOWN_PYTHON": PY})
    env.update({"REA_VIDEO_HOME": str(base / "home"), "REA_VIDEO_MODELS": str(base / "models")})
    assert "SMBF_TEARDOWN_ALLOW_ONLINE" not in env
    out = base / "package"
    cmd = [PY, "-m", "rea_video", "decompose", str(FIXTURE), "-o", str(out), "--lang", "en", *LIGHT]
    code, so, se = smbf_proc.run(cmd, 900, env=env, cwd=str(TD.VENDOR))
    assert code == 0, (code, se[-800:])
    return out


def test_engine_takes_the_stored_video_apart_offline(package, monkeypatch):
    monkeypatch.setenv("SMBF_TEARDOWN_PYTHON", PY)
    assert TD.availability()["status"] == "OK"
    assert (package / "breakdown.json").is_file()
    td = TD.from_package(package, python=PY)
    assert td["status"] == "OK" and td["online"] is False
    assert td["shots"]["count"] == 2 and td["cuts"] == [2.0], (td["shots"], td["cuts"])  # the one hard cut of the fixture, at 2.0 s
    assert td["tool"]["commit"] == "70a0d5e" and td["caveats"]


def test_the_adapter_output_is_accepted_by_the_report_schema(package):
    from helpers import valid_report
    rep = valid_report()
    rep["video_teardown"] = TD.from_package(package, python=PY)
    assert S.validate(rep) == []
