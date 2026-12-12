"""The run store: two creators of one folder, a run that has content, and the quote check on lookalike characters. Offline; the
two-writer test starts real processes."""
import os
import time
from pathlib import Path

import pytest

import smbf_store as cs
from research_children import run_children


def test_two_processes_creating_one_run_folder_do_not_both_win(tmp_path):
    root = tmp_path / "shared-run"
    results = run_children(tmp_path, [("create", root)] * 5)
    assert sorted(results) == ["exists"] * 4 + ["ok"]
    st = cs.RunStore.open(root)
    assert st.meta()["next_ids"] == {"S": 1, "e": 1, "q": 1} and st.evidence() == []


def test_creating_over_a_run_that_has_content_keeps_it(tmp_path):
    st = cs.RunStore.create(tmp_path / "run", "A question?")
    st.add_query("one", "one", None, 1, results=[])
    with pytest.raises(cs.StoreError):
        cs.RunStore.create(tmp_path / "run", "Another?")
    assert [q["id"] for q in cs.RunStore.open(tmp_path / "run").queries()] == ["q1"]
    (tmp_path / "empty").mkdir()
    assert cs.RunStore.create(tmp_path / "empty", "An empty folder is fine?").meta()["next_ids"]["q"] == 1


def test_numbers_that_are_not_plain_digits_are_not_folded_into_digits():
    text = "the dose was 1² milligrams today"
    assert cs.find_verbatim(text, "the dose was 12 milligrams today") is None
    assert cs.find_verbatim(text, "the dose was 1² milligrams today") == (0, len(text))
    assert cs.find_verbatim("a pill of 10₂ grams exactly here", "a pill of 102 grams exactly here") is None
    assert cs.find_verbatim("room ② of the hall at night", "room 4 of the hall at night") is None
    assert cs.find_verbatim("a ½ cup of sugar and flour", "a 1⁄2 cup of sugar and flour") is None
    assert cs.normalize("１２３ and ﬁnance") == "123 and finance"          # fullwidth digits and ligatures still fold


def test_a_quote_cannot_start_or_end_inside_a_word_across_an_apostrophe_or_a_hyphen():
    assert cs.find_verbatim("We don't panic everyone in the room today", "t panic everyone in") is None
    assert cs.find_verbatim("We don’t panic everyone in the room today", "t panic everyone in") is None
    assert cs.find_verbatim("We don't panic everyone in the room today", "panic everyone in the") is not None
    assert cs.find_verbatim("xxxxxxxx infra-structure plan", "xxxxxxxx infra-") is None
    assert cs.find_verbatim("xxxxxxxx infra-structure plan", "xxxxxxxx infra-structure") is not None
    assert cs.find_verbatim("He said 'hello there' to everyone", "hello there' to every") is None
    assert cs.find_verbatim("He said 'hello there' to everyone", "hello there' to everyone") is not None
    assert cs.find_verbatim("The bridge—opened today and was long", "opened today and was") is not None       # a dash is not a joiner
    assert cs.find_verbatim("a well-known bridge opened", "well-known bridge opened") is not None


def test_a_quote_cannot_end_before_an_apostrophe_or_hyphen_that_joins_two_letters():
    assert cs.find_verbatim("the observers don't dispute this measured result", "the observers don") is None
    assert cs.find_verbatim("the observers don't dispute this measured result", "the observers") is not None
    assert cs.find_verbatim("the club will re-sign the player next season", "the club will re") is None
    assert cs.find_verbatim("the club will re-sign the player next season", "the club will re-sign") is not None
    assert cs.find_verbatim("the club will re–sign the player next season", "the club will re") is not None   # a dash is not a joiner


def test_look_alike_apostrophes_and_hyphens_join_two_letters_on_both_sides_of_a_quote():
    for mark in ("‘", "‚", "‛", "′", "´", "`", "ʼ"):
        text = f"the observers don{mark}t dispute this measured result"
        assert cs.find_verbatim(text, "t dispute this measured") is None, mark
        assert cs.find_verbatim(text, "the observers don") is None, mark
        assert cs.find_verbatim(text, "dispute this measured result") is not None, mark
    for mark in ("‐", "‑", "﹣", "－"):
        text = f"the club will re{mark}sign the player next season"
        assert cs.find_verbatim(text, "sign the player next") is None, mark
        assert cs.find_verbatim(text, "the club will re") is None, mark
    for mark in ("–", "—"):
        text = f"the club will re{mark}sign the player next season"
        assert cs.find_verbatim(text, "sign the player next") is not None, mark
        assert cs.find_verbatim(text, "the club will re") is not None, mark


def _busy_reads(monkeypatch, failures):
    real = cs._read_regular
    state = {"left": failures, "calls": 0}

    def read_regular(path, cap):
        if path.name == "run.json":
            state["calls"] += 1
            if state["left"] > 0:
                state["left"] -= 1
                raise PermissionError(13, "the file is being replaced")
        return real(path, cap)
    monkeypatch.setattr(cs, "_read_regular", read_regular)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    return state


@pytest.mark.skipif(os.name != "nt", reason="the wait exists for Windows sharing violations")
def test_a_run_file_that_is_being_replaced_is_waited_for(tmp_path, monkeypatch):
    st = cs.RunStore.create(tmp_path / "run", "A question?")
    state = _busy_reads(monkeypatch, 20)
    assert st.meta()["question"] == "A question?" and state["calls"] == 21


def test_a_run_file_that_stays_unreadable_is_a_clean_error(tmp_path, monkeypatch):
    st = cs.RunStore.create(tmp_path / "run", "A question?")
    state = _busy_reads(monkeypatch, 10_000)
    with pytest.raises(cs.StoreError, match="cannot be read"):
        st.meta()
    assert state["calls"] <= cs.READ_ATTEMPTS


def test_a_fullwidth_apostrophe_joins_two_letters_like_the_ascii_one():
    for mark in ("\uff07",):                                  # Unicode compatibility turns it into a plain apostrophe
        text = f"the observers don{mark}t dispute this measured result"
        assert cs.find_verbatim(text, "the observers don") is None
        assert cs.find_verbatim(text, "t dispute this measured") is None
        assert cs.find_verbatim(text, "dispute this measured result") is not None
    text = "the club will re\uff0dsign the player next season"      # the fullwidth hyphen
    assert cs.find_verbatim(text, "the club will re") is None and cs.find_verbatim(text, "sign the player next") is None


def test_a_file_of_the_run_that_is_not_a_regular_file_is_refused_after_it_is_opened(tmp_path, monkeypatch):
    import stat as st_mod
    st = cs.RunStore.create(tmp_path / "run", "A question?")
    class Pipe:
        st_mode = st_mod.S_IFIFO | 0o600

    class OsWithAPipe:
        """The store's own view of `os`, with fstat answering "a pipe". `cs.os` is the one shared os module, so patching fstat on it
        would also fool the test runner, which calls os.fstat after the test body to read its captured output."""
        fstat = staticmethod(lambda fd: Pipe())

        def __getattr__(self, name):
            return getattr(os, name)

    monkeypatch.setattr(cs, "os", OsWithAPipe())
    with pytest.raises(cs.StoreError, match="not a regular file"):
        st.read_json("run.json")


@pytest.mark.skipif(os.name == "nt", reason="Windows refuses to open a folder, so the open itself is the refusal there")
def test_a_folder_that_opens_in_the_place_of_a_run_file_is_refused_by_the_store_and_not_by_the_system(tmp_path):
    st = cs.RunStore.create(tmp_path / "run", "A question?")
    (tmp_path / "run" / "folder.json").mkdir()
    with pytest.raises(cs.StoreError, match="not a regular file"):
        st.read_json("folder.json")


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs a named pipe")
def test_a_named_pipe_in_the_place_of_a_run_file_does_not_block_the_read(tmp_path):
    st = cs.RunStore.create(tmp_path / "run", "A question?")
    (tmp_path / "run" / "run.json").unlink()
    os.mkfifo(tmp_path / "run" / "run.json")
    with pytest.raises(cs.StoreError, match="not a regular file"):
        st.read_json("run.json")
