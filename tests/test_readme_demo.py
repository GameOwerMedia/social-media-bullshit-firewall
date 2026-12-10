"""The offline example in the README runs as written and ends as documented (the outside verifiers will copy it)."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SMBF = ROOT / "skills" / "social-media-bullshit-firewall" / "scripts" / "smbf.py"
D = ROOT / "docs" / "examples" / "research-demo"


def _run(args, home, cwd):
    env = {k: v for k, v in os.environ.items() if not k.startswith("SMBF_")}
    env["SMBF_HOME"] = str(home)
    p = subprocess.run([sys.executable, str(SMBF), *args], capture_output=True, text=True, env=env, cwd=str(cwd), timeout=120)
    assert p.returncode == 0, (args, p.stderr[-400:])
    return p.stdout


def test_the_readme_demo_runs_as_written(tmp_path):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    block = re.search(r"```bash\n(?:REPO=[^\n]*\n)?SMBF=.*?\n```", readme, re.S).group(0)
    cmds = [ln for ln in block.splitlines() if ln.startswith("python $SMBF ")]
    assert len(cmds) == 9, cmds
    for ln in cmds:
        args = [a.strip('"') for a in re.findall(r'"[^"]*"|\S+', ln)[2:]]
        args = [a.replace("$D", str(D)) for a in args]
        out = _run(args, tmp_path / "home", tmp_path)
    assert out.lstrip().startswith("# ") or "BULLSHIT LEVEL" in out, "the last command renders the gated report"
    assert "Answer gate" in out and "Unsupported: 1" in out and "Single source: 1" in out and "Entailment not checked" in out
    gated = (tmp_path / "demo-gated.md").read_text(encoding="utf-8")
    assert "[UNSUPPORTED G5: number '1,420 metres' is not in the span]" in gated and "[single source]" in gated
    rep = json.loads((tmp_path / "demo-report.json").read_text(encoding="utf-8"))
    assert rep["answer_gate"]["header"]["labels"]["UNSUPPORTED"] == 1 and rep["claims"][0]["verdict"] == "MIXED", "the verdict is not changed by the gate"
    assert rep["answer_gate"]["header"]["sentences"] == 2, "the headings the glue adds around each rationale are not sentences"
