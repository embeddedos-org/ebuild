# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""run_all_tests.py must use its own interpreter's pytest, from any directory.

It ran a bare ``pytest`` in the current directory. With a virtualenv that was
not activated that raised FileNotFoundError or used another Python's pytest,
and from any other directory the test paths did not exist.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "run_all_tests.py"


def test_the_running_python_tests_the_repository(tmp_path):
    # A stand-in pytest package, so the suite does not run inside itself.
    fake = tmp_path / "lib" / "pytest"
    fake.mkdir(parents=True)
    log = tmp_path / "call.json"
    (fake / "__init__.py").write_text("")
    (fake / "__main__.py").write_text(
        "import json, os, sys\n"
        f"with open({str(log)!r}, 'w') as f:\n"
        "    json.dump([sys.executable, os.getcwd(), sys.argv[1:]], f)\n"
        "sys.exit(3)\n"
    )
    (tmp_path / "bin").mkdir()
    env = dict(os.environ, PATH=str(tmp_path / "bin"), PYTHONPATH=str(tmp_path / "lib"))

    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        capture_output=True, text=True, check=False, cwd=tmp_path, env=env,
    )

    assert result.returncode == 3, result.stderr
    python, cwd, args = json.loads(log.read_text())
    assert Path(python) == Path(sys.executable)
    assert Path(cwd).resolve() == SCRIPT.parent
    assert "tests/unit" in args
