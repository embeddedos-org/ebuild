# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The terminal eZip finds 7-Zip where its Windows installer puts it.

That folder is not on PATH, so eZip also looks for 7z.exe by its full path.
It did so with ``where``, which rejects a full path, and 7-Zip was always "not
found". The command built for it would have failed too: cmd.exe strips the
outer quotes of a command that starts with a quote.
"""

import os
import sys

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = [
    needs_c_compiler,
    pytest.mark.skipif(sys.platform != "win32", reason="Windows install path"),
]


@pytest.fixture(scope="module")
def ezip(tmp_path_factory):
    """eZip with a stand-in 7z.exe, in a folder with a space, off PATH."""
    folder = tmp_path_factory.mktemp("7z") / "7 Zip"
    folder.mkdir()
    build(folder, r"""
#include <stdio.h>
int main(int argc, char **argv) {
    printf("7Z");
    for (int i = 1; i < argc; i++) printf(" [%s]", argv[i]);
    puts("");
    return 0;
}
""").rename(folder / "7z.exe")
    path = str(folder / "7z.exe").replace("\\", "\\\\")
    return build(tmp_path_factory.mktemp("ezip"), PRELUDE + r"""
#undef system
#define INSTALLED_7Z "%s"
#include "ezip.c"
int main(void) { setvbuf(stdout, NULL, _IONBF, 0); run_ezip(); return 0; }
""" % path)


def type_into(ezip, typed):
    system32 = os.path.join(os.environ["SystemRoot"], "System32")
    return run(ezip, typed, env=dict(os.environ, PATH=system32)).stdout


def test_an_installed_7zip_is_found(ezip):
    out = type_into(ezip, "0\n")
    assert "7-Zip: INSTALLED" in out


def test_it_is_run_with_the_paths_given(ezip):
    out = type_into(ezip, "2\nmy file.7z\nout dir\n\n0\n")
    assert "7Z [x] [my file.7z] [-oout dir] [-y]" in out
    assert "Extraction complete!" in out
