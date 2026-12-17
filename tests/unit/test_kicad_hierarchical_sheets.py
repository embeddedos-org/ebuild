# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A hierarchical KiCad schematic is read with all of its sub-sheets.

A KiCad project whose root sheet only places sub-sheets -- the MCU on
``mcu.kicad_sch``, the sensors on ``sensors.kicad_sch`` -- keeps its parts in
those files; the root holds ``(sheet ... (property "Sheetfile" ...))`` entries.
KiCadParser read the root file alone, so such a design parsed to no components
and ``ebuild analyze`` reported no MCU and no peripherals for it.
"""

from pathlib import Path

from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer
from ebuild.eos_ai.kicad_parser import KiCadParser


def _symbol(ref: str, value: str, x: int) -> str:
    return (
        f'(symbol (lib_id "Lib:{value}") (at {x} 50 0)'
        f' (property "Reference" "{ref}" (at {x} 40 0))'
        f' (property "Value" "{value}" (at {x} 45 0)))'
    )


def _sheet(prop: str, filename: str) -> str:
    return (
        '(sheet (at 20 20) (size 30 20)'
        f' (property "{prop}" "{filename}" (at 20 19 0))'
        f' (property "{prop.replace("file", "name")}" "{filename[:-10]}" (at 20 18 0)))'
    )


def _write(path: Path, *items: str) -> Path:
    path.write_text(
        "(kicad_sch (version 20230121) (generator eeschema) (lib_symbols) "
        + " ".join(items) + ")",
        encoding="utf-8",
    )
    return path


def _hierarchy(tmp_path: Path, prop: str = "Sheetfile") -> Path:
    _write(tmp_path / "mcu.kicad_sch", _symbol("U1", "STM32F407VGT6", 100))
    _write(tmp_path / "sensors.kicad_sch", _symbol("U2", "BME280", 100))
    return _write(
        tmp_path / "board.kicad_sch",
        _symbol("J1", "Conn_01x04", 10),
        _sheet(prop, "mcu.kicad_sch"),
        _sheet(prop, "sensors.kicad_sch"),
    )


def test_components_on_sub_sheets_are_parsed(tmp_path: Path) -> None:
    result = KiCadParser().parse(str(_hierarchy(tmp_path)))

    assert result.errors == []
    assert [c.reference for c in result.components] == ["J1", "U1", "U2"]
    assert result.find_mcu().value == "STM32F407VGT6"


def test_kicad6_sheet_file_property_is_followed(tmp_path: Path) -> None:
    # KiCad 6 spelled the property "Sheet file"; KiCad 7 renamed it.
    result = KiCadParser().parse(str(_hierarchy(tmp_path, prop="Sheet file")))

    assert [c.reference for c in result.components] == ["J1", "U1", "U2"]


def test_analyzer_finds_the_mcu_on_a_sub_sheet(tmp_path: Path) -> None:
    profile = EosHardwareAnalyzer().interpret_file(str(_hierarchy(tmp_path)))

    assert (profile.mcu, profile.arch) == ("STM32F4", "arm")
    assert profile.has_peripheral("i2c")


def test_sheet_placed_twice_or_in_a_cycle_is_read_once(tmp_path: Path) -> None:
    _write(
        tmp_path / "child.kicad_sch",
        _symbol("U2", "BME280", 100),
        _sheet("Sheetfile", "board.kicad_sch"),
    )
    root = _write(
        tmp_path / "board.kicad_sch",
        _symbol("U1", "STM32F407VGT6", 10),
        _sheet("Sheetfile", "child.kicad_sch"),
        _sheet("Sheetfile", "child.kicad_sch"),
    )

    result = KiCadParser().parse(str(root))

    assert [c.reference for c in result.components] == ["U1", "U2"]


def test_missing_sub_sheet_does_not_discard_the_root(tmp_path: Path) -> None:
    root = _write(
        tmp_path / "board.kicad_sch",
        _symbol("U1", "STM32F407VGT6", 10),
        _sheet("Sheetfile", "gone.kicad_sch"),
    )

    result = KiCadParser().parse(str(root))

    assert result.errors == []
    assert [c.reference for c in result.components] == ["U1"]
