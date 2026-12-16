# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""MCUs the analyzer can detect must not get another architecture's eos board.

EOS_BOARD_MAP is matched by MCU name prefix. Some entries were keyed by
architecture instead ("pru", "hexagon", "riscv32", "sparc64"), which no MCU
name starts with. AM335X_PRU fell through to "am3", a Panasonic MN103 board,
and the 32-bit SIFIVE_E to the 64-bit sifive_u board; others got no board.
"""

import pytest

from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer
from ebuild.eos_ai.eos_project_generator import EosProjectGenerator


@pytest.mark.parametrize(
    "text, board",
    [
        ("am335x_pru", "generic-pru.yaml"),
        ("sifive_e", "generic-riscv32.yaml"),
        ("gd32vf103", "generic-riscv32.yaml"),
        ("tms570lc", "tms570.yaml"),
        ("sdm845_dsp", "generic-hexagon.yaml"),
        ("ultrasparc_t2", "generic-sparc64.yaml"),
        ("lpc2368", "generic-arm7tdmi.yaml"),
        ("stm32u5", "generic-cortex-m33.yaml"),
        ("rp2040", "generic-cortex-m0plus.yaml"),
        # The shorter prefixes keep their boards.
        ("am33", "generic-mn103.yaml"),
        ("sifive_u", "sifive_u.yaml"),
    ],
)
def test_detected_mcu_gets_its_own_family_board(text: str, board: str) -> None:
    profile = EosHardwareAnalyzer().interpret_text(text)
    assert EosProjectGenerator().resolve_manifest(profile).eos_files == [f"boards/{board}"]
