# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""What the CAD pipeline reads from a board file, and what it falls back to."""

import importlib.util
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[2] / "tools" / "cad_pipeline.py"

FULL = """
(title "Demo") (rev "B2") (company "ACME")
(eos_mmap "BOOT_FLASH" "0x08000000" "0x00100000" "rx")
(eos_mmap "sram" "0x20000000" "0x00020000" "rwx")
(eos_mmap "RAM_LPDDR4" "0x40000000" "0x10000000" "rwx")
(eos_cpu (arch "aarch64") (core "cortex-a72") (freq_mhz 1500) (endian "big")
  (fpu "neon") (stack_size "0x4000") (entry_symbol "kmain") (boot_symbol "boot"))
(eos_peripheral (name "uart0") (compatible "arm,pl011") (base "0x09000000") (irq 33))
(eos_peripheral (name "gpio0") (irq -1))
(eos_peripheral (base "0x0a000000"))
"""


@pytest.fixture
def tool():
    spec = importlib.util.spec_from_file_location("cad_pipeline", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _parse(tool, tmp_path, text):
    board_file = tmp_path / "board.kicad_pcb"
    board_file.write_text(text, encoding="utf-8")
    return tool.parse_kicad_pcb(str(board_file))


def test_every_attribute_is_read(tool, tmp_path):
    board = _parse(tool, tmp_path, FULL)

    assert (board.title, board.revision, board.company) == ("Demo", "B2", "ACME")
    assert board.cpu == tool.CpuDef(
        arch="aarch64", core="cortex-a72", freq_mhz=1500, endian="big", fpu="neon",
        stack_size=0x4000, entry_symbol="kmain", boot_symbol="boot")
    assert [(p.name, p.compatible, p.base, p.irq) for p in board.peripherals] == [
        ("uart0", "arm,pl011", 0x09000000, 33),
        ("gpio0", "unknown", 0, -1),
        ("unknown", "unknown", 0x0A000000, -1),
    ]


def test_missing_attributes_get_their_defaults(tool, tmp_path):
    board = _parse(tool, tmp_path, '(eos_cpu (arch "aarch64"))')

    default = tool.BoardDef()
    assert (board.title, board.revision, board.company) == (
        default.title, default.revision, default.company)
    assert board.cpu == tool.CpuDef(
        arch="aarch64", core="cortex-a57", freq_mhz=1000, endian="little",
        fpu="neon-fp-armv8", stack_size=0x10000, entry_symbol="eos_kernel_entry",
        boot_symbol="_start")


def test_lpddr4_is_preferred_to_another_ram(tool, tmp_path):
    board = _parse(tool, tmp_path, FULL)
    assert "memory@40000000" in tool.gen_device_tree(board)

    board.memory = [r for r in board.memory if r.name != "RAM_LPDDR4"]
    assert "memory@20000000" in tool.gen_device_tree(board)
