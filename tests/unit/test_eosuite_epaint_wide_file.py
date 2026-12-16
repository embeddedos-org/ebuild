# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Opening a file in the terminal ePaint puts each line on one row.

A line over 255 characters was read in pieces and each piece took a canvas
row, which pushed the rest of the picture down. Tabs and carriage returns
went onto the canvas as they are and moved the cursor when it was drawn.
"""

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler


def rows_after_opening(tmp_path, content):
    path = tmp_path / "picture.txt"
    path.write_bytes(content)
    binary = build(tmp_path, PRELUDE + r"""
#include "epaint.c"
int main(void) {
    paint_load();
    puts("");
    for (int y = 0; y < CANVAS_H; y++) printf("ROW%.*s|\n", CANVAS_W, canvas[y]);
    return 0;
}
""")
    out = run(binary, "%s\n" % path).stdout
    return [line[3:-1].rstrip() for line in out.splitlines()
            if line.startswith("ROW")]


def test_a_long_line_takes_one_row(tmp_path):
    rows = rows_after_opening(tmp_path, b"#" * 600 + b"\nnext\n")
    assert rows[:3] == ["#" * 60, "next", ""]


def test_control_characters_become_spaces(tmp_path):
    rows = rows_after_opening(tmp_path, b"a\tb\x1bc\nd\r\n")
    assert rows[:3] == ["a b c", "d", ""]


def test_a_normal_picture_is_unchanged(tmp_path):
    picture = ["", "  ##", "%s" % ("o" * 60)] + ["x"] * 20
    rows = rows_after_opening(tmp_path, "\n".join(picture).encode())
    assert rows == picture[:20]
