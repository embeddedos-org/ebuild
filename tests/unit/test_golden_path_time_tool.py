# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""tools/golden-path-time.py must record an unavailable ebuild as BLOCKED.

The script promises that a leg which cannot run is recorded "never as a
failure of the script itself" and that it exits 0 once the measurement is
done. With ``ebuild`` not on PATH the first leg raised FileNotFoundError and
nothing was measured or written.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

TOOL = Path(__file__).resolve().parents[2] / "tools" / "golden-path-time.py"


def test_a_missing_ebuild_blocks_the_legs_and_not_the_script(tmp_path):
    log = tmp_path / "legs.json"
    empty = tmp_path / "bin"
    empty.mkdir()
    env = dict(os.environ)
    env["PATH"] = str(empty)

    result = subprocess.run(
        [sys.executable, str(TOOL), "--ebuild-checkout", str(tmp_path),
         "--log", str(log)],
        capture_output=True, text=True, check=False, env=env, cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr
    legs = json.loads(log.read_text(encoding="utf-8"))["legs"]
    assert len(legs) == 5
    assert {leg["status"] for leg in legs} == {"BLOCKED"}
    assert "cannot run ebuild" in legs[0]["detail"]
