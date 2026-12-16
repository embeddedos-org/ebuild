# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The generated linker script must link the kernel at its load offset.

The script set ``. = ORIGIN(RAM) + 0x80000`` and then put .text in the RAM
region. ld takes the address of a section with a region from that region, not
from ``.``, so the kernel was linked at the very start of RAM.
"""

import importlib.util
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SAMPLE = REPO / "samples" / "eos_reference_board.kicad_pcb"


def _has_gnu_binutils():
    if not all(shutil.which(tool) for tool in ("gcc", "ld", "objdump")):
        return False
    version = subprocess.run(["ld", "--version"], capture_output=True, text=True)
    return "GNU ld" in version.stdout


@pytest.mark.skipif(not _has_gnu_binutils(), reason="needs gcc and GNU binutils")
def test_sections_start_at_the_load_offset(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "cad_pipeline", REPO / "tools" / "cad_pipeline.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    script = tool.gen_linker_script(tool.parse_kicad_pcb(str(SAMPLE)))
    # The host's ld links host code, so only the aarch64 lines are dropped.
    (tmp_path / "board.ld").write_text(
        re.sub(r"OUTPUT_(FORMAT|ARCH)\(.*\)\n", "", script), encoding="utf-8")
    (tmp_path / "start.s").write_text(
        ".globl _start\n.text\n_start:\n  nop\n.data\n  .long 1\n")
    subprocess.run(["gcc", "-c", "start.s", "-o", "start.o"], cwd=tmp_path, check=True)

    # A Windows executable's addresses are relative to an image base.
    image_base = ["--image-base", "0"] if os.name == "nt" else []
    subprocess.run(
        ["ld", *image_base, "-T", "board.ld", "start.o", "-o", "kernel"],
        cwd=tmp_path, check=True)

    headers = subprocess.run(
        ["objdump", "-h", "kernel"],
        cwd=tmp_path, capture_output=True, text=True, check=True).stdout
    address = {
        name: int(vma, 16) for name, vma in
        re.findall(r"^\s*\d+\s+(\.\w+)\s+[0-9a-f]+\s+([0-9a-f]+)", headers, re.M)}
    ram = 0x40000000
    assert address[".text"] == ram + 0x80000
    assert ram + 0x80000 < address[".data"] < ram + 0x90000
