# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The validator accepts every architecture the hardware analyzer detects.

``EosConfigValidator.VALID_ARCHS`` listed 14 architectures; the analyzer
detects about 50. A board.yaml that ``EosConfigGenerator`` wrote for an
MSP430, AVR, FR-V, V850, TriCore, ... part was reported as
"Unknown arch 'msp430'" by ``ebuild generate-configs``, although eBoot ships
a board port for several of them.
"""

import pytest

from ebuild.eos_ai.eos_config_generator import EosConfigGenerator
from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer
from ebuild.eos_ai.eos_validator import EosConfigValidator

_DETECTED_ARCHS = sorted({props["arch"]
                          for props in EosHardwareAnalyzer.MCU_DATABASE.values()})


@pytest.mark.parametrize("arch", _DETECTED_ARCHS)
def test_detected_arch_is_not_reported_unknown(arch):
    assert arch in EosConfigValidator.VALID_ARCHS


@pytest.mark.parametrize("text", ["msp430fr5994", "atmega328p", "tc397"])
def test_generated_board_yaml_has_no_arch_warning(tmp_path, text):
    profile = EosHardwareAnalyzer().interpret_text(text)
    board = EosConfigGenerator(str(tmp_path)).generate_board_yaml(profile)

    result = EosConfigValidator().validate_board(str(board))

    assert [w for w in result.warnings if w.field == "arch"] == []


def test_an_unknown_arch_is_still_reported(tmp_path):
    board = tmp_path / "board.yaml"
    board.write_text("board:\n  name: demo\n  arch: z80\n", encoding="utf-8")

    result = EosConfigValidator().validate_board(str(board))

    assert [w.field for w in result.warnings if w.field == "arch"] == ["arch"]
