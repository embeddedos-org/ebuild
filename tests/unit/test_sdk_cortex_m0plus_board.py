# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project
"""A Cortex-M0+ part must get the cortex_m0plus eBoot board, not cortex_m0.

The hardware analyzer spells the core ``cortex-m0+``. Core matching strips
separators before comparing, and it stripped the ``+`` with them, so the
part normalised to ``cortexm0`` and resolved to the plain Cortex-M0 board.
"""

from ebuild.eos_ai.eos_hw_analyzer import HardwareProfile
from ebuild.sdk_generator import _resolve_eboot_board_dir, board_dir_for_core


def test_cortex_m0plus_core_resolves_to_m0plus_board():
    assert board_dir_for_core("cortex-m0+") == "cortex_m0plus"
    assert board_dir_for_core("Cortex-M0+") == "cortex_m0plus"
    assert board_dir_for_core("cortex-m0plus") == "cortex_m0plus"


def test_plain_cortex_m0_keeps_m0_board():
    assert board_dir_for_core("cortex-m0") == "cortex_m0"
    assert board_dir_for_core("cortex_m0") == "cortex_m0"


def test_detected_stm32l072_gets_m0plus_board():
    """stm32l072 has no MCU row, so its board comes from its core."""
    profile = HardwareProfile()
    profile.mcu = "STM32L072"
    profile.arch = "arm"
    profile.core = "cortex-m0+"
    assert _resolve_eboot_board_dir("stm32l072", profile) == "cortex_m0plus"
