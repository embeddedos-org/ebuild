# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The terminal eConverter does not say "Done" when it has no converter.

The image command ends in an echo that tells the user what to install. The
echo succeeds, so the whole command did, and "Done: out.png" followed.
"""

import os

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler
APP = '#include "econverter.c"\n' \
      "int main(void) { run_econverter(); return 0; }\n"


@pytest.mark.parametrize("resize", ["", "800x600"])
def test_a_missing_converter_is_a_failure(tmp_path, resize):
    binary = build(tmp_path, PRELUDE + "#undef system\n" + APP)
    # No ImageMagick or FFmpeg here; "where" and "command -v" still work.
    path = str(tmp_path)
    if os.name == "nt":
        path = os.path.join(os.environ["SystemRoot"], "System32")
    out = run(binary, "1\nin.png\nout.png\n%s\n\n0\n" % resize,
              env=dict(os.environ, PATH=path), cwd=tmp_path).stdout
    assert "Install ImageMagick or FFmpeg" in out
    assert "Conversion failed." in out
    assert "Done" not in out


def test_a_successful_command_is_done(tmp_path):
    binary = build(tmp_path, PRELUDE + APP)
    assert "Done: out.png" in run(binary, "1\nin.png\nout.png\n\n\n0\n").stdout
