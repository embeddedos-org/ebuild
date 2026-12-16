# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Numeric character references in the terminal eWeb do not lose text.

After "&#" everything up to the next ";" was replaced by one space, wherever
that was. "R&#D" swallowed the text behind it, up to the end of the page, and
"don&#39;t" was shown as "don t".
"""

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler


@pytest.fixture(scope="module")
def strip(tmp_path_factory):
    return build(tmp_path_factory.mktemp("eweb"), PRELUDE + r"""
#include "eweb.c"
int main(int argc, char **argv) {
    char out[256];
    strip_html(argv[1], out, sizeof(out));
    fputs(out, stdout);
    return 0;
}
""")


@pytest.mark.parametrize("html, text", [
    ("R&#D and more text", "R&#D and more text"),
    ("a &#; b", "a &#; b"),
    ("don&#39;t", "don't"),
    ("don&#x27;t", "don't"),
    ("x &#60; y &#38 z", "x < y & z"),
    ("a&#8212;b", "a b"),
    ("a&#160;b", "a b"),
    ("a &amp;&lt;b&gt; c", "a &<b> c"),
])
def test_references(strip, html, text):
    assert run(strip, args=[html]).stdout == text
