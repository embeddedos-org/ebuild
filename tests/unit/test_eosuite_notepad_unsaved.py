# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""":o" and ":n" in the terminal eNotepad do not discard unsaved text.

":q" refuses while the buffer is modified, but opening a file or starting a
new one threw the text away without a word.
"""

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler


@pytest.fixture(scope="module")
def notepad(tmp_path_factory):
    return build(tmp_path_factory.mktemp("notepad"), PRELUDE
                 + '#include "notepad.c"\n'
                 + "int main(void) { run_notepad(); return 0; }\n")


@pytest.fixture
def other(tmp_path):
    path = tmp_path / "other.txt"
    path.write_text("other\n")
    return path


def saved(notepad, tmp_path, typed):
    """Type ``typed``, then save the buffer to a new file and return it."""
    target = tmp_path / "saved.txt"
    out = run(notepad, "%s:w\n%s\n:q!\n" % (typed, target)).stdout
    return out, target.read_text() if target.exists() else None


def test_new_keeps_unsaved_text(notepad, tmp_path):
    out, text = saved(notepad, tmp_path, "draft\n:n\n")
    assert text == "draft\n"
    assert "Unsaved changes! Use :w" in out


def test_open_keeps_unsaved_text(notepad, tmp_path, other):
    out, _ = saved(notepad, tmp_path, "draft\n:o\n")
    assert "Unsaved changes! Use :w" in out
    assert "Open file:" not in out


def test_the_forced_forms_discard_it(notepad, tmp_path, other):
    assert saved(notepad, tmp_path, "draft\n:n!\nfresh\n")[1] == "fresh\n"
    out, _ = saved(notepad, tmp_path, "draft\n:o!\n%s\n" % other)
    assert "Loaded" in out


def test_an_unmodified_buffer_needs_no_force(notepad, tmp_path, other):
    out, _ = saved(notepad, tmp_path, ":o\n%s\n:n\n" % other)
    assert "Loaded" in out
    assert "Unsaved" not in out


def test_quit_still_warns(notepad):
    out = run(notepad, "draft\n:q\n:q!\n").stdout
    assert "Use :wq to save and quit, or :q! to force quit." in out
