# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The MCU must be found wherever it is among a schematic's parts.

The analyzer took the first part whose name looked like an MCU and stopped.
That guess is a substring match, so an IMX219 camera ("imx") or a Samtec
connector ("sam") listed before the real MCU left the profile with no MCU.
For Eagle it also read only the part's value, although the part number is
normally in the deviceset.
"""

from pathlib import Path

import pytest

from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer, HardwareProfile


def _kicad(tmp_path: Path, *values: str) -> HardwareProfile:
    symbols = "".join(
        f'(symbol (lib_id "Lib:P{i}") (at {i} 0 0)'
        f' (property "Reference" "U{i}") (property "Value" "{v}"))'
        for i, v in enumerate(values)
    )
    sch = tmp_path / "board.kicad_sch"
    sch.write_text(f"(kicad_sch (version 20230121) {symbols})", encoding="utf-8")
    return EosHardwareAnalyzer().interpret_file(str(sch))


def _eagle(tmp_path: Path, *parts: str) -> HardwareProfile:
    sch = tmp_path / "board.sch"
    sch.write_text(
        '<?xml version="1.0"?><eagle version="9.6.2"><drawing><schematic><parts>'
        + "".join(parts)
        + "</parts></schematic></drawing></eagle>",
        encoding="utf-8",
    )
    return EosHardwareAnalyzer().interpret_file(str(sch))


@pytest.mark.parametrize("decoy", ["IMX219", "SAMTEC_TSW-102"])
def test_kicad_part_that_only_looks_like_an_mcu_is_skipped(tmp_path: Path, decoy: str) -> None:
    profile = _kicad(tmp_path, decoy, "STM32F407VGT6")
    assert (profile.mcu, profile.arch, profile.vendor) == ("STM32F4", "arm", "ST")


def test_eagle_part_that_only_looks_like_an_mcu_is_skipped(tmp_path: Path) -> None:
    profile = _eagle(
        tmp_path,
        '<part name="CAM1" library="x" deviceset="IMX219" device="" value="IMX219"/>',
        '<part name="U1" library="st" deviceset="STM32F407" device="" value="STM32F407"/>',
    )
    assert profile.mcu == "STM32F4"


def test_eagle_mcu_is_read_from_the_deviceset(tmp_path: Path) -> None:
    profile = _eagle(
        tmp_path,
        '<part name="U1" library="st" deviceset="STM32F407VGT6" device="" value="MAIN MCU"/>',
    )
    assert (profile.mcu, profile.core) == ("STM32F4", "cortex-m4")


def test_first_known_mcu_still_wins(tmp_path: Path) -> None:
    assert _kicad(tmp_path, "nRF52840", "STM32F407VGT6").mcu == "NRF52840"


def test_no_known_mcu_leaves_the_fields_empty(tmp_path: Path) -> None:
    assert _kicad(tmp_path, "IMX219").mcu == ""
