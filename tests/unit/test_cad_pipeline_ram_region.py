# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The generated linker script must name the RAM region the board declares.

gen_linker_script() finds RAM by looking for "RAM" in the region names, but
every section was placed in a literal ``RAM_LPDDR4``. A board that calls it
``SRAM`` got a script whose region does not exist. GNU ld only warns about
that and links the program outside the board's RAM.
"""

import importlib.util
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SAMPLE = REPO / "samples" / "eos_reference_board.kicad_pcb"


def _load_tool():
    spec = importlib.util.spec_from_file_location(
        "cad_pipeline", REPO / "tools" / "cad_pipeline.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _script(tmp_path, ram_name):
    tool = _load_tool()
    board = tmp_path / "board.kicad_pcb"
    board.write_text(
        SAMPLE.read_text(encoding="utf-8").replace("RAM_LPDDR4", ram_name),
        encoding="utf-8")
    return tool.gen_linker_script(tool.parse_kicad_pcb(str(board)))


def _has_gnu_ld():
    if not shutil.which("ld") or not shutil.which("gcc"):
        return False
    version = subprocess.run(["ld", "--version"], capture_output=True, text=True)
    return "GNU ld" in version.stdout


@pytest.mark.parametrize("ram_name", ["SRAM", "RAM_LPDDR4"])
def test_every_region_used_is_declared(tmp_path, ram_name):
    script = _script(tmp_path, ram_name)

    used = set(re.findall(r"ORIGIN\((\w+)\)", script))
    used |= set(re.findall(r"\} > (\w+)", script))
    assert used == {ram_name}


@pytest.mark.skipif(not _has_gnu_ld(), reason="needs gcc and GNU ld")
@pytest.mark.parametrize("ram_name", ["SRAM", "RAM_LPDDR4"])
def test_gnu_ld_knows_the_region(tmp_path, ram_name):
    # The host's ld links host code, so only the aarch64 lines are dropped.
    script = re.sub(r"OUTPUT_(FORMAT|ARCH)\(.*\)\n", "", _script(tmp_path, ram_name))
    (tmp_path / "board.ld").write_text(script, encoding="utf-8")
    (tmp_path / "start.s").write_text(".globl _start\n.text\n_start:\n  nop\n")
    subprocess.run(["gcc", "-c", "start.s", "-o", "start.o"], cwd=tmp_path, check=True)

    result = subprocess.run(
        ["ld", "-T", "board.ld", "start.o", "-o", "out"],
        cwd=tmp_path, capture_output=True, text=True, check=False)

    assert result.returncode == 0, result.stderr
    assert "not declared" not in result.stderr
