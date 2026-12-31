# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""An Eagle schematic's SDA, SCL or MOSI nets must be recognised as buses.

``interpret_eagle`` said it read peripherals from "SDA, SCL, MOSI, etc." but
looked the net names up in PERIPHERAL_KEYWORDS, which has none of those. The
same board drawn in KiCad was reported with its buses.
"""

from pathlib import Path
from typing import List, Tuple

import pytest

from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer


def _peripherals(tmp_path: Path, *nets: str) -> List[Tuple[str, str]]:
    body = "".join(
        f'<net name="{n}"><segment><pinref part="U1" gate="G$1" pin="P{i}"/></segment></net>'
        for i, n in enumerate(nets)
    )
    sch = tmp_path / "board.sch"
    sch.write_text(
        '<?xml version="1.0"?><eagle version="9.6.2"><drawing><schematic><parts>'
        '<part name="U1" library="st" deviceset="STM32F407" device="" value="STM32F407"/>'
        f"</parts><sheets><sheet><nets>{body}</nets></sheet></sheets>"
        "</schematic></drawing></eagle>",
        encoding="utf-8",
    )
    profile = EosHardwareAnalyzer().interpret_file(str(sch))
    return [(p.name, p.peripheral_type) for p in profile.peripherals]


@pytest.mark.parametrize(
    "nets, expected",
    [
        (("SDA", "SCL"), [("I2C", "i2c")]),
        (("MOSI", "MISO", "SCK"), [("SPI", "spi")]),
        (("SDA", "MOSI"), [("I2C", "i2c"), ("SPI", "spi")]),
    ],
)
def test_bus_signal_nets_are_detected(tmp_path: Path, nets, expected) -> None:
    assert _peripherals(tmp_path, *nets) == expected


def test_a_net_that_names_its_peripheral_is_reported_once(tmp_path: Path) -> None:
    assert _peripherals(tmp_path, "I2C1_SDA", "I2C1_SCL") == [("I2C1_SDA", "i2c")]


def test_unrelated_nets_add_nothing(tmp_path: Path) -> None:
    assert _peripherals(tmp_path, "GND", "VCC", "NRST") == []
