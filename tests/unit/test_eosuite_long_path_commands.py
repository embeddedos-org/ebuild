# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A long path does not cut off the command that an EoSuite app runs.

The apps accept a path of 511 characters and repeat it up to eight times in
one command, but the buffer was often sized for two or three copies. The rest
of the command was lost without a message and the shell ran what was left.
ePlay's folder list broke for a folder of about 115 characters on Windows.
"""

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler

PATH = "p" * 490
CASES = {
    "eplay-file": ("eplay", "1\n{0}\n\n0\n"),
    "eplay-folder": ("eplay", "2\n{0}\ny\n\n0\n"),
    "eplay-url": ("eplay", "3\n{0}\n\n0\n"),
    "eplay-info": ("eplay", "4\n{0}\n\n0\n"),
    "econverter-image": ("econverter", "1\n{0}\n{0}\n800x600\n\n0\n"),
    "econverter-document": ("econverter", "2\n{0}\n1\n\n0\n"),
    "econverter-video": ("econverter", "3\n{0}\n{0}\n3\n\n0\n"),
    "econverter-encoding": ("econverter", "4\n{0}\n1\n\n0\n"),
    "epdf-view": ("epdf", "1\n{0}\n1\n\n0\n"),
    "epdf-info": ("epdf", "2\n{0}\n\n0\n"),
    "epdf-text-stamp": ("epdf", "3\n{0}\n1\nname\n0\n\n0\n"),
    "epdf-image-stamp": ("epdf", "3\n{0}\n2\n{0}\n1\n\n0\n"),
    "epdf-certificate": ("epdf", "3\n{0}\n3\n{0}\n{0}\n\n0\n"),
    "epdf-merge": ("epdf", "4\n{0} {0} {0}\n{0}\n\n0\n"),
    "epdf-extract": ("epdf", "5\n{0}\n2\n1-3\n\n0\n"),
    "epdf-to-images": ("epdf", "6\n{0}\n2\n\n0\n"),
    "epdf-to-docx": ("epdf", "6\n{0}\n4\n\n0\n"),
    "ezip-list": ("ezip", "1\n{0}\n\n0\n"),
    "ezip-extract": ("ezip", "2\n{0}\n{0}\n\n0\n"),
}


@pytest.fixture(scope="module")
def apps(tmp_path_factory):
    return {
        app: build(tmp_path_factory.mktemp(app), PRELUDE + r"""
#include <stdarg.h>
static int checked_snprintf(char *out, size_t size, const char *format, ...) {
    va_list args;
    va_start(args, format);
    int length = vsnprintf(out, size, format, args);
    va_end(args);
    if (length >= (int)size) printf("CUT %d to %d\n", length, (int)size);
    return length;
}
#define snprintf checked_snprintf
#include "APP.c"
int main(void) { fake_system_result = 1; run_APP(); return 0; }
""".replace("APP", app))
        for app in ("eplay", "econverter", "epdf", "ezip")}


@pytest.mark.parametrize("case", sorted(CASES))
def test_the_whole_command_is_run(apps, case):
    app, typed = CASES[case]
    out = run(apps[app], typed.format(PATH)).stdout
    assert "CMD<" in out
    assert "CUT" not in out
