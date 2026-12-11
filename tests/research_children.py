"""Helper of the two-writer tests (not a test module): starts real processes that wait for one signal and then write the
same run folder together."""
import subprocess
import sys
import time
from pathlib import Path

import smbf_research

SCRIPTS = str(Path(smbf_research.__file__).resolve().parent)

CHILD = r"""
import json, os, sys, time
sys.path.insert(0, sys.argv[1])
import smbf_store as cs
import smbf_research as cr
mode, root, go = sys.argv[2], sys.argv[3], sys.argv[4]
while not os.path.exists(go):
    time.sleep(0.002)
if mode == "create":
    try:
        cs.RunStore.create(root, "A question?")
        print("ok")
    except cs.StoreError:
        print("exists")
elif mode == "fetches":
    eng = cr.Engine(cs.RunStore.open(root))
    for i in range(25):
        eng._budget_check("fetch", spend="fetches")
elif mode.startswith("run:"):
    eng = cr.Engine(cs.RunStore.open(root))
    try:
        print("duplicate" if eng.run_query(mode[4:], results=[])["duplicate"] else "ok")
    except cr.BudgetExceeded:
        print("budget")
    except cr.ResearchError:
        print("busy")
elif mode == "queries":
    st = cs.RunStore.open(root)
    for i in range(25):
        st.add_query(f"query {i}", f"query {i}", None, 1, results=[])
"""


def run_children(tmp_path, jobs):
    go = tmp_path / "go"
    procs = [subprocess.Popen([sys.executable, "-I", "-c", CHILD, SCRIPTS, mode, str(root), str(go)], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True) for mode, root in jobs]
    time.sleep(1.0)                                  # every child is waiting at the line: they start together
    go.write_text("go")
    outs = [p.communicate(timeout=240) for p in procs]
    for p, (out, err) in zip(procs, outs):
        assert p.returncode == 0, err
    return [o[0].strip() for o in outs]
