# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Device tree addresses above 4 GiB must be split into two 32-bit cells.

The tree declares two cells per address and size, but the high cell was a
literal 0 and the whole number went into the low one. A board with 4 GiB of
RAM got the cell ``0x100000000``, which does not fit in 32 bits.
"""

import importlib.util
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SAMPLE = REPO / "samples" / "eos_reference_board.kicad_pcb"


def _reg_values(tmp_path, ram_base, ram_size, uart_base):
    """Generate a tree and return the (address, size) of each reg property."""
    spec = importlib.util.spec_from_file_location(
        "cad_pipeline", REPO / "tools" / "cad_pipeline.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    board_file = tmp_path / "board.kicad_pcb"
    board_file.write_text(
        SAMPLE.read_text(encoding="utf-8")
        .replace('"RAM_LPDDR4"  "0x40000000" "0x20000000"',
                 f'"RAM_LPDDR4" "{ram_base:#x}" "{ram_size:#x}"')
        .replace('(base "0x09000000")', f'(base "{uart_base:#x}")'),
        encoding="utf-8")
    dts = tool.gen_device_tree(tool.parse_kicad_pcb(str(board_file)))

    values = []
    for cells in re.findall(r"reg = <(\S+ \S+ \S+ \S+)>;", dts):
        numbers = [int(cell, 16) for cell in cells.split()]
        assert all(n <= 0xFFFFFFFF for n in numbers), cells
        values.append((numbers[0] << 32 | numbers[1], numbers[2] << 32 | numbers[3]))
    return values


@pytest.mark.parametrize("ram_base, ram_size, uart_base", [
    (0x40000000, 0x20000000, 0x09000000),
    (0x80000000, 0x100000000, 0x09000000),
    (0x880000000, 0x380000000, 0x1C00000000),
])
def test_addresses_and_sizes_survive(tmp_path, ram_base, ram_size, uart_base):
    values = _reg_values(tmp_path, ram_base, ram_size, uart_base)

    assert values[0] == (ram_base, ram_size)
    assert values[1] == (uart_base, 0x1000)
