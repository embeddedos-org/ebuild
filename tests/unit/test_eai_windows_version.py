# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""`eai status` names the Windows version it runs on.

The version structure was zeroed and printed without being filled in, so every
machine was "Windows 0.0 (Build 0)".
"""

import sys

import pytest

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = [
    needs_c_compiler,
    pytest.mark.skipif(sys.platform != "win32", reason="Windows adapter"),
]


def test_status_shows_the_windows_version(tmp_path):
    version = sys.getwindowsversion()
    result = run(build(tmp_path, "eai"), "status")
    assert (f"device:    Windows {version.major}.{version.minor} "
            f"(Build {version.build})") in result.stdout
