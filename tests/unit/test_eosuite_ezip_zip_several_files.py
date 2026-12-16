# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Zipping several files in the terminal eZip works without 7-Zip.

eZip asks for "Files/folders to compress (space-separated)" and passed the
answer to PowerShell's Compress-Archive as typed. PowerShell separates the
values of an argument with commas, so more than one file was an error.
"""

import os
import sys
import zipfile

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = [
    needs_c_compiler,
    pytest.mark.skipif(sys.platform != "win32", reason="PowerShell fallback"),
]


@pytest.fixture(scope="module")
def ezip(tmp_path_factory):
    return build(tmp_path_factory.mktemp("ezip"), PRELUDE + r"""
#undef system
#include "ezip.c"
int main(void) { run_ezip(); return 0; }
""")


@pytest.mark.parametrize("typed, names", [
    ("a.txt b.txt", ["a.txt", "b.txt"]),
    ("a.txt", ["a.txt"]),
    ('"two words.txt"  a.txt', ["a.txt", "two words.txt"]),
    ("it's.txt b.txt", ["b.txt", "it's.txt"]),
])
def test_the_files_typed_are_in_the_archive(ezip, tmp_path, typed, names):
    for name in ("a.txt", "b.txt", "two words.txt", "it's.txt"):
        (tmp_path / name).write_text(name)
    root = os.environ["SystemRoot"]
    env = dict(os.environ, PATH=os.pathsep.join([
        root + r"\System32", root + r"\System32\WindowsPowerShell\v1.0"]))
    env.pop("PSModulePath", None)
    out = run(ezip, "3\n1\nout\n%s\n\n0\n" % typed, cwd=tmp_path, env=env,
              timeout=120).stdout
    assert "Archive created: out.zip" in out
    with zipfile.ZipFile(tmp_path / "out.zip") as archive:
        assert sorted(archive.namelist()) == names
