import sys

import smbf_proc


def test_run_returns_output_and_code():
    code, out, err = smbf_proc.run([sys.executable, "-c", "print('hi')"], 30)
    assert code == 0 and out.strip() == "hi"


def test_missing_program_is_127_not_an_exception():
    code, out, err = smbf_proc.run(["definitely-not-a-real-program-smbf"], 5)
    assert code == 127 and "cannot start" in err


def test_timeout_kills_the_process_and_returns_124():
    code, out, err = smbf_proc.run([sys.executable, "-c", "import time; time.sleep(30)"], 1)
    assert code == 124 and "timed out" in err
