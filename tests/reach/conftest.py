import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))          # helpers
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "social-media-bullshit-firewall" / "scripts"))   # the modules under test

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_handles_process_state():
    import smbf_namecheck
    smbf_namecheck._reset_process_state_for_tests()
    yield
    smbf_namecheck._reset_process_state_for_tests()
