# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Saving a file in the terminal eNotepad never drops part of it.

The buffer holds 1000 lines of 255 characters. A longer file was cut to the
first 1000 lines without a word and a longer line was split in two, and ":w"
then wrote that back over the original.
"""

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler


@pytest.fixture(scope="module")
def notepad(tmp_path_factory):
    return build(tmp_path_factory.mktemp("notepad"), PRELUDE
                 + '#include "notepad.c"\n'
                 + "int main(void) { run_notepad(); return 0; }\n")


def open_and_save(notepad, tmp_path, content):
    path = tmp_path / "file.txt"
    path.write_bytes(content)
    # ":w" asks for a name when nothing was loaded; answer with an empty line.
    out = run(notepad, ":o\n%s\n:w\n\n:q!\n" % path).stdout
    return out, path.read_bytes().replace(b"\r\n", b"\n")


@pytest.mark.parametrize("content", [
    b"line\n" * 1500,
    b"a" * 400 + b"\nsecond\n",
    b"a" * 255 + b"\nsecond\n",
    b"text\0binary\nsecond\n",
    b"before\rafter\nsecond\n",
    b"old\rmac\r",
], ids=["1500-lines", "400-characters", "255-characters", "nul-byte",
        "carriage-return", "old-mac-lines"])
def test_a_file_that_does_not_fit_is_refused(notepad, tmp_path, content):
    out, saved = open_and_save(notepad, tmp_path, content)
    assert saved == content
    assert "Loaded" not in out
    assert "at most 1000 lines" in out


@pytest.mark.parametrize("content", [
    b"line\n" * 1000,
    b"a" * 254 + b"\nsecond\n",
    b"\n\nthird\n",
    b"dos\r\nlines\r\n",
], ids=["1000-lines", "254-characters", "empty-lines", "dos-lines"])
def test_a_file_that_fits_is_saved_unchanged(notepad, tmp_path, content):
    out, saved = open_and_save(notepad, tmp_path, content)
    assert saved == content.replace(b"\r\n", b"\n")
    assert "Loaded" in out and "Saved" in out


def test_a_refused_file_leaves_the_buffer_alone(notepad, tmp_path):
    big = tmp_path / "big.txt"
    big.write_bytes(b"line\n" * 1500)
    kept = tmp_path / "kept.txt"
    # Saved before ":o", which may ask about unsaved text.
    run(notepad, "my text\n:w\n%s\n:o\n%s\nmore\n:w\n:q\n" % (kept, big))
    assert kept.read_text() == "my text\nmore\n"
