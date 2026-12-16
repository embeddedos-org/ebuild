# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The generated CMake toolchain must point at the generated linker script.

Both files are written to the output directory, but the toolchain looked for
eos_generated.ld in ``CMAKE_CURRENT_SOURCE_DIR``, the directory of the project
being built, where the pipeline never puts it.
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(not shutil.which("cmake"), reason="needs cmake")
def test_the_linker_script_is_found_from_another_project(tmp_path):
    output = tmp_path / "generated files"
    subprocess.run(
        [sys.executable, str(REPO / "tools" / "cad_pipeline.py"),
         str(REPO / "samples" / "eos_reference_board.kicad_pcb"), str(output)],
        capture_output=True, check=True)
    project = tmp_path / "project"
    project.mkdir()
    # LANGUAGES NONE: the flags are read without needing the cross compiler.
    (project / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.16)\n"
        "project(demo LANGUAGES NONE)\n"
        'message(STATUS "FLAGS=${CMAKE_EXE_LINKER_FLAGS_INIT}")\n')

    result = subprocess.run(
        ["cmake", "-S", str(project), "-B", str(tmp_path / "build"),
         f"-DCMAKE_TOOLCHAIN_FILE={(output / 'eos_toolchain.cmake').as_posix()}"],
        capture_output=True, text=True, check=False)

    assert result.returncode == 0, result.stderr
    flags = re.search(r"FLAGS=(.*)", result.stdout).group(1)
    script = re.match(r'-T "?(.+?eos_generated\.ld)"? -nostdlib', flags).group(1)
    assert Path(script).is_file(), flags
    assert '"' in flags, "a path with a space must reach the linker as one argument"
