# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A command must not die because its output stream is a legacy code page.

On Windows, stdout that is redirected or piped is encoded as cp1252, which
has no check mark or arrow. Both appear in ordinary status messages.
"""

import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

RECIPE = """package: demo
version: "1.0"
url: https://example.com/demo-1.0.tar.gz
checksum: sha256:{digest}
build: cmake
""".format(digest="0" * 64)

BUILD_YAML = """name: app
version: "1"
packages:
  - name: demo
    version: "1.0"
"""


def run_cli(args, cwd, encoding):
    env = dict(os.environ, PYTHONIOENCODING=encoding, PYTHONPATH=str(REPO_ROOT))
    return subprocess.run(
        [sys.executable, "-m", "ebuild", *args],
        cwd=str(cwd), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )


def make_project(tmp_path):
    (tmp_path / "recipes").mkdir()
    (tmp_path / "recipes" / "demo.yaml").write_text(RECIPE, encoding="utf-8")
    (tmp_path / "build.yaml").write_text(BUILD_YAML, encoding="utf-8")


def test_list_packages_completes_on_cp1252_stdout(tmp_path):
    make_project(tmp_path)
    # The bare encoding means errors="strict", as for a redirected stdout.
    result = run_cli(["list-packages"], tmp_path, "cp1252:strict")
    stderr = result.stderr.decode("utf-8", "replace")
    assert result.returncode == 0, stderr
    assert "UnicodeEncodeError" not in stderr
    assert b"recipe found" in result.stdout


def test_utf8_stdout_still_gets_the_real_characters(tmp_path):
    make_project(tmp_path)
    result = run_cli(["list-packages"], tmp_path, "utf-8:strict")
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    assert "\u2713 recipe found" in result.stdout.decode("utf-8")
