# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""An x86_64 design must get eBoot's x86_64_efi board.

The analyzer names the MCU "X86_64", but the MCU-to-board table only had the
key "x86_64_efi", which is longer and so can never be a prefix of it. The
generated eBoot project had no board port.
"""

from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer
from ebuild.eos_ai.eos_project_generator import EosProjectGenerator
from ebuild.sdk_generator import EBOOT_BOARD, board_dir_for_mcu


def test_x86_64_project_includes_the_efi_board() -> None:
    profile = EosHardwareAnalyzer().interpret_text("x86_64 server")
    manifest = EosProjectGenerator().resolve_manifest(profile)
    assert manifest.eboot_board == "x86_64_efi"
    assert "boards/x86_64_efi" in manifest.eboot_dirs


def test_both_board_tables_agree() -> None:
    assert board_dir_for_mcu("X86_64") == EBOOT_BOARD["x86_64"]


def test_32_bit_x86_is_unchanged() -> None:
    assert board_dir_for_mcu("i486") == "x86"
