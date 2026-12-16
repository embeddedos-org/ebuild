# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Pins of a KiCad 6+ schematic take their name and position from lib_symbols.

A placed symbol lists its pins as ``(pin "1" (uuid ...))``. The parser read the
``uuid`` list as the pin name (``"['uuid', '...']"``) and, finding no ``at``,
put every pin at (0, 0). No label could ever be matched to a pin, so every net
was empty and no bus was inferred from net names.
"""

from pathlib import Path
from typing import Dict, Tuple

import pytest

from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer
from ebuild.eos_ai.kicad_parser import KiCadParser, KiCadParseResult

_LIB = """
  (lib_symbols
    (symbol "MCU:Demo" (pin_names (offset 1.016))
      (property "Reference" "U" (at 0 0 0))
      (symbol "Demo_0_1" (rectangle (start -5 5) (end 5 -5)))
      (symbol "Demo_1_1"
        (pin bidirectional line (at 10.16 2.54 180) (length 2.54)
          (name "PB7" (effects)) (number "1" (effects)))
        (pin power_in line (at 0 -7.62 90) (length 2.54)
          (name "~" (effects)) (number "2" (effects))))
      (symbol "Demo_2_1"
        (pin input line (at -10.16 0 0) (length 2.54)
          (name "PC0" (effects)) (number "3" (effects))))))
"""


def _parse(tmp_path: Path, placed: str, labels: str = "") -> KiCadParseResult:
    sch = tmp_path / "board.kicad_sch"
    sch.write_text(
        f'(kicad_sch (version 20230121) (generator eeschema) {_LIB} {labels}\n{placed})',
        encoding="utf-8",
    )
    result = KiCadParser().parse(str(sch))
    assert result.errors == []
    return result


def _symbol(at: str = "100 100 0", extra: str = "(unit 1)", pins: str = "") -> str:
    return f"""(symbol (lib_id "MCU:Demo") (at {at}) {extra}
      (property "Reference" "U1" (at 0 0 0)) (property "Value" "STM32F407" (at 0 0 0))
      {pins or '(pin "1" (uuid aaaa)) (pin "2" (uuid bbbb))'})"""


def test_pin_name_and_type_come_from_the_library(tmp_path: Path) -> None:
    pins = _parse(tmp_path, _symbol()).components[0].pins
    assert [(p.number, p.name, p.pin_type) for p in pins] == [
        ("1", "PB7", "bidirectional"),
        ("2", "", "power_in"),
    ]


@pytest.mark.parametrize(
    "at, mirror, expected",
    [
        # Library pin 1 is at (10.16, 2.54), y up; the sheet's y points down.
        ("100 100 0", "", (110.16, 97.46)),
        ("100 100 90", "", (97.46, 89.84)),
        ("100 100 180", "", (89.84, 102.54)),
        ("100 100 270", "", (102.54, 110.16)),
        ("100 100 0", "(mirror x)", (110.16, 102.54)),
        ("100 100 0", "(mirror y)", (89.84, 97.46)),
    ],
)
def test_pin_position_follows_the_placed_symbol(
    tmp_path: Path, at: str, mirror: str, expected: Tuple[float, float]
) -> None:
    pin = _parse(tmp_path, _symbol(at, f"{mirror} (unit 1)")).components[0].pins[0]
    assert pin.position == pytest.approx(expected)


def test_label_on_a_pin_names_its_net(tmp_path: Path) -> None:
    result = _parse(
        tmp_path, _symbol(), '(label "I2C1_SDA" (at 110.16 97.46 0)) (label "OTHER" (at 50 50 0))'
    )
    nets: Dict[str, list] = {n.name: n.pins for n in result.nets}
    assert nets == {"I2C1_SDA": [("U1", "1")], "OTHER": []}
    assert KiCadParser().infer_peripheral_connections(result) == {"I2C_SDA": ["U1.1"]}


def test_bus_reaches_the_hardware_profile(tmp_path: Path) -> None:
    _parse(tmp_path, _symbol(), '(global_label "SDA" (at 110.16 97.46 0))')
    profile = EosHardwareAnalyzer().interpret_file(str(tmp_path / "board.kicad_sch"))
    assert profile.has_peripheral("i2c")


def test_a_unit_only_gets_its_own_pins(tmp_path: Path) -> None:
    all_pins = '(pin "1" (uuid a)) (pin "2" (uuid b)) (pin "3" (uuid c))'
    result = _parse(
        tmp_path,
        _symbol("100 100 0", "(unit 1)", all_pins) + _symbol("200 100 0", "(unit 2)", all_pins),
    )
    assert [[p.number for p in c.pins] for c in result.components] == [["1", "2"], ["3"]]
    assert result.components[1].pins[0].position == pytest.approx((189.84, 100.0))


def test_alternate_pin_function_is_the_name(tmp_path: Path) -> None:
    pins = '(pin "1" (uuid a) (alternate "I2C1_SDA"))'
    assert _parse(tmp_path, _symbol(pins=pins)).components[0].pins[0].name == "I2C1_SDA"


def test_pins_without_a_library_entry_are_kept(tmp_path: Path) -> None:
    placed = """(symbol (lib_id "Missing:Part") (at 10 10 0)
      (property "Reference" "U2") (property "Value" "X")
      (pin "1" (uuid a)) (pin "2" "OUT" (at 12 10 0)))"""
    pins = _parse(tmp_path, placed).components[0].pins
    assert [(p.number, p.name, p.position) for p in pins] == [
        ("1", "", (0.0, 0.0)),
        ("2", "OUT", (12.0, 10.0)),
    ]
