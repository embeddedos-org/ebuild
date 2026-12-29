# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""KiCadParser net extraction from labels, in schematic order.

Pins how label, global_label and hierarchical_label nodes become nets:
nets appear in first-seen order, a repeated name adds no second net, an
empty name still makes a net but never matches a pin, and when several
labels sit near one pin the last one in the file sets ``pin.net``.
"""

from pathlib import Path

from ebuild.eos_ai.kicad_parser import KiCadParser

_SCHEMATIC = '''(kicad_sch (version 20231120) (generator "eeschema")
  (symbol (lib_id "MCU:X") (at 0 0 0)
    (property "Reference" "U1")
    (property "Value" "X")
    (pin "1" "PA0" (at 10 10 0))
    (pin "2" "PA1" (at 20 20 0))
    (pin "3")
  )
  (global_label "VCC" (at 10 10 0))
  (label "SDA" (at 20.5 20.5 0))
  (hierarchical_label "SCL" (at 50 50 0))
  (label "VCC" (at 99 99 0))
  (label "" (at 10 10 0))
  (label)
  (label "SDA2" (at 10 11 0))
)
'''


def _parse(tmp_path: Path):
    sch = tmp_path / "board.kicad_sch"
    sch.write_text(_SCHEMATIC, encoding="utf-8")
    result = KiCadParser().parse(str(sch))
    assert result.errors == []
    return result


def test_nets_follow_label_order_and_collect_nearby_pins(tmp_path: Path) -> None:
    result = _parse(tmp_path)

    assert [(n.name, n.pins) for n in result.nets] == [
        ("VCC", [("U1", "1")]),
        ("SDA", [("U1", "2")]),
        ("SCL", []),
        ("", []),
        ("SDA2", [("U1", "1")]),
    ]


def test_pins_take_number_name_and_last_matching_label(tmp_path: Path) -> None:
    result = _parse(tmp_path)

    (u1,) = result.components
    assert [(p.number, p.name, p.net, p.position) for p in u1.pins] == [
        ("1", "PA0", "SDA2", (10.0, 10.0)),
        ("2", "PA1", "SDA", (20.0, 20.0)),
    ]
