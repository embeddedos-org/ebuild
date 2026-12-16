# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""infer_peripheral_connections() must not read a bus into unrelated net names.

The patterns matched anywhere in the name: ``SDATA`` contains ``sda``, and
``can.*h`` / ``can.*l`` accept any later H or L, so ``SCAN_CLK`` was reported
as CAN_L and ``CAN_SHIELD`` as CAN_H. Each one enabled a bus driver the board
does not have.
"""

import pytest

from ebuild.eos_ai.kicad_parser import KiCadNet, KiCadParser, KiCadParseResult


def _classify(net_name: str) -> dict:
    result = KiCadParseResult(nets=[KiCadNet(name=net_name, pins=[("U1", "5")])])
    return KiCadParser().infer_peripheral_connections(result)


@pytest.mark.parametrize(
    "net",
    ["SDATA", "I2S_SDATA", "AC97_SDATA_OUT", "SCLR", "SCAN_CLK", "SCAN_ENABLE", "CAN_SHIELD",
     "CAN_SLEEP", "CANCEL", "VOLCANO_LED"],
)
def test_unrelated_nets_are_not_a_bus(net: str) -> None:
    assert _classify(net) == {}


@pytest.mark.parametrize(
    "net, bus",
    [
        ("SDA", "I2C_SDA"),
        ("SDA1", "I2C_SDA"),
        ("I2C1_SDA", "I2C_SDA"),
        ("I2CSDA", "I2C_SDA"),
        ("SDA_3V3", "I2C_SDA"),
        ("SCL", "I2C_SCL"),
        ("i2c2_scl", "I2C_SCL"),
        ("CANH", "CAN_H"),
        ("CAN_H", "CAN_H"),
        ("CAN1_H", "CAN_H"),
        ("CAN_BUS_HI", "CAN_H"),
        ("FDCAN1_H", "CAN_H"),
        ("/comms/CAN_L", "CAN_L"),
        ("CANL", "CAN_L"),
        ("CAN0-LOW", "CAN_L"),
    ],
)
def test_real_bus_nets_still_match(net: str, bus: str) -> None:
    assert _classify(net) == {bus: ["U1.5"]}
