# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Text stored in a terminal eBuffer slot is kept as typed, or it says so.

A slot holds 4095 bytes. Lines that no longer fitted were skipped one by one,
so a shorter line further down was still stored and the text had a hole in
it. A file was cut at 4095 bytes, and a line over 511 characters was broken
up with extra newlines. None of that was mentioned.
"""

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler


@pytest.fixture(scope="module")
def ebuffer(tmp_path_factory):
    return build(tmp_path_factory.mktemp("ebuffer"), PRELUDE
                 + '#include "ebuffer.c"\n'
                 + "int main(void) { run_ebuffer(); return 0; }\n")


def store(ebuffer, tmp_path, text):
    """Type ``text`` into slot 1, save the slot, return the output and file."""
    saved = tmp_path / "saved.txt"
    out = run(ebuffer, "1\n1\nname\n%sEND\n5\n1\n%s\n\n0\n" % (text, saved)).stdout
    return out, saved.read_text()


def test_a_long_line_is_not_broken_up(ebuffer, tmp_path):
    line = "x" * 1500 + "\n"
    out, text = store(ebuffer, tmp_path, line + "next\n")
    assert text == line + "next\n"
    assert "full" not in out


def test_end_inside_a_long_line_does_not_finish_the_text(ebuffer, tmp_path):
    line = "x" * 511 + "END\n"
    assert store(ebuffer, tmp_path, line)[1] == line


def test_text_that_does_not_fit_is_cut_at_one_place_and_reported(ebuffer, tmp_path):
    lines = [str(n) * 500 + "\n" for n in range(1, 10)]
    out, text = store(ebuffer, tmp_path, "".join(lines) + "last\n")
    assert text == "".join(lines[:8])
    assert "The slot is full. The rest of the text was not stored." in out


@pytest.mark.parametrize("size, cut", [(4095, False), (4096, True)])
def test_a_cut_file_is_reported(ebuffer, tmp_path, size, cut):
    path = tmp_path / "in.txt"
    path.write_bytes(b"a" * size)
    out = run(ebuffer, "6\n1\n%s\n\n0\n" % path).stdout
    assert "Loaded 4095 bytes." in out
    assert ("The rest of the file was not loaded." in out) is cut
