# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""What is typed at an EoSuite prompt is used without its newline.

Covers every app that takes a line with ``trim_nl()``. The last line of the
input may have no newline at all, and spaces are part of what was typed.
"""

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler

TYPED = " my file.x "
# app: (input up to the typed line, text around it in the output)
CASES = {
    "eplay": ("1\n", "Playing: {}"),
    "econverter": ("4\n", 'mime-encoding "{}"'),
    "epdf": ("2\n", "PDF Information: {}"),
    "evpn": ("2\n", '--config "{}"'),
    "ebuffer": ("1\n1\n", "  1    {}"),
    "echat": ("2\n", 'Cannot resolve "{}"'),
    "eweb": ("3\n", "Loading: https://{} ..."),
}


def harness(tmp_path, app):
    return build(tmp_path, PRELUDE + '#include "%s.c"\n' % app
                 + "int main(void) { run_%s(); return 0; }\n" % app)


@pytest.mark.parametrize("app", sorted(CASES))
def test_the_newline_is_removed(tmp_path, app):
    before, shown = CASES[app]
    typed = "a..b" if app == "echat" else TYPED
    out = run(harness(tmp_path, app), before + typed + "\n\nEND\n0\n\n0\n").stdout
    assert shown.format(typed) in out.replace("'", '"')


@pytest.mark.parametrize("app", ["eplay", "epdf", "eweb"])
def test_a_last_line_without_newline_is_complete(tmp_path, app):
    before, shown = CASES[app]
    out = run(harness(tmp_path, app), before + TYPED).stdout
    assert shown.format(TYPED) in out


def test_epaint_saves_to_the_typed_name(tmp_path):
    binary = build(tmp_path, PRELUDE + '#include "epaint.c"\n'
                   "int main(void) { canvas_clear(); paint_save(); return 0; }\n")
    run(binary, "my picture.txt\n", cwd=tmp_path)
    assert (tmp_path / "my picture.txt").is_file()
