# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Paging past the end of a file in the EoSuite hex viewer stays aligned.

"n" on the last page jumped to ``file_size - page_size``. For a 300-byte file
that is offset 44: the rows started at 0x2C under a 00..0F column header, so
every byte was shown under the wrong column, and the page went backwards.
"""

import re

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler


@pytest.fixture(scope="module")
def viewer(tmp_path_factory):
    return build(tmp_path_factory.mktemp("hex"), PRELUDE
                 + '#include "hex_viewer.c"\n'
                 + "int main(void) { run_hex_viewer(); return 0; }\n")


def offsets(viewer, tmp_path, size, *commands):
    """The offset shown for each page of a ``size``-byte file (256 a page)."""
    path = tmp_path / "data.bin"
    path.write_bytes(bytes(i % 251 for i in range(size)))
    typed = "\n".join([str(path), *commands, "q"]) + "\n"
    out = run(viewer, typed).stdout
    return [int(value, 16) for value in re.findall(r"Offset: 0x(\w+)", out)]


def test_next_on_the_last_page_stays_there(viewer, tmp_path):
    assert offsets(viewer, tmp_path, 300, "n", "n", "n") == [0, 256, 256, 256]


def test_next_does_not_open_an_empty_page(viewer, tmp_path):
    assert offsets(viewer, tmp_path, 512, "n", "n") == [0, 256, 256]


def test_next_in_a_one_page_file_stays_at_the_start(viewer, tmp_path):
    assert offsets(viewer, tmp_path, 100, "n") == [0, 0]


def test_previous_and_goto_are_unchanged(viewer, tmp_path):
    assert offsets(viewer, tmp_path, 1000, "n", "n", "p", "g", "0x123", "p") == [
        0, 256, 512, 256, 0x120, 32]
