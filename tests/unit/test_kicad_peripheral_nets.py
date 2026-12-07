# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""infer_peripheral_connections() must file an SPI SCLK net under SPI_SCK.

The I2C_SCL pattern was ``scl``, checked before the SPI_SCK pattern, and
``scl`` is a substring of ``SCLK``. So ``SPI_SCLK``, ``SCLK`` or
``SPI1_SCLK`` were reported as an I2C clock, and the ``sclk`` alternative in
the SPI_SCK pattern could never be reached.
"""

import pytest

from ebuild.eos_ai.kicad_parser import KiCadNet, KiCadParser, KiCadParseResult


def _classify(net_name: str) -> dict:
    result = KiCadParseResult(nets=[KiCadNet(name=net_name, pins=[("U1", "5"), ("U2", "3")])])
    return KiCadParser().infer_peripheral_connections(result)


@pytest.mark.parametrize("net", ["SPI_SCLK", "SCLK", "spi1_sclk", "LCD_SCLK", "SPI_SCK", "SPI2_CLK"])
def test_spi_clock_nets_are_spi_sck(net: str) -> None:
    assert _classify(net) == {"SPI_SCK": ["U1.5", "U2.3"]}


@pytest.mark.parametrize("net", ["SCL", "I2C_SCL", "i2c1_scl", "I2C_SCLK", "TOUCH_SCL"])
def test_i2c_clock_nets_stay_i2c_scl(net: str) -> None:
    assert _classify(net) == {"I2C_SCL": ["U1.5", "U2.3"]}


def test_spi_and_i2c_clocks_on_one_board_are_kept_apart() -> None:
    result = KiCadParseResult(
        nets=[
            KiCadNet(name="I2C_SCL", pins=[("U1", "PB6"), ("U2", "SCL")]),
            KiCadNet(name="SPI_SCLK", pins=[("U1", "PA5"), ("U3", "SCLK")]),
        ]
    )
    assert KiCadParser().infer_peripheral_connections(result) == {
        "I2C_SCL": ["U1.PB6", "U2.SCL"],
        "SPI_SCK": ["U1.PA5", "U3.SCLK"],
    }
