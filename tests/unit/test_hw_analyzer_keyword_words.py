# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Peripheral keywords must not be found inside ordinary words.

Every keyword was a plain substring test, so "programmable", "cable" and even
"EOS_ENABLE_UART" enabled Bluetooth LE, "maximum" and "azimuth" an IMU,
"scanning" a CAN bus, "method" Ethernet and "broadcast" an ADC.
"""

from pathlib import Path
from typing import Set

import pytest

from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer


def _types(text: str) -> Set[str]:
    return {p.peripheral_type for p in EosHardwareAnalyzer().interpret_text(text).peripherals}


@pytest.mark.parametrize(
    "text",
    [
        "programmable board with a 5 m cable",
        "EOS_ENABLE",
        "maximum current, 45 degree azimuth",
        "scanning cannot be cancelled",
        "boot method",
        "broadcast roadmap",
        "spindle, shortcut key",
        "Motorola MC68000",
        "SCSI connector, as the manual said",
    ],
)
def test_ordinary_words_are_not_peripherals(text: str) -> None:
    assert _types(text) == set()


@pytest.mark.parametrize(
    "text, expected",
    [
        ("CAN, BLE, IMU, SPI", {"can", "ble", "imu", "spi"}),
        ("FDCAN1 and CANopen", {"can"}),
        ("CAN_TX on PA12", {"can"}),
        ("2x CANFD", {"can"}),
        ("QSPI flash, SPI1, SPIM0", {"spi"}),
        ("ETH_MDC, ethernet", {"ethernet"}),
        ("MIPI-CSI", {"camera"}),
        ("SAI2", {"audio"}),
        ("SDADC1, 12-bit ADCs", {"adc"}),
        ("DAC1, DMAMUX, RTC", {"dac", "dma", "rtc"}),
        ("VSPI, SDMA, VDAC0, VADC", {"spi", "dma", "dac", "adc"}),
        ("servomotor, 2 motors", {"motor"}),
        # Net names often join the signal to the bus.
        ("CANRX CANTX", {"can"}),
        ("SPICLK SPIMOSI SPICS", {"spi"}),
        ("ETHRXD0 ETHTXEN ETHMDIO", {"ethernet"}),
        ("ADCIN1 DACOUT", {"adc", "dac"}),
        # Long keywords stay substrings: vendor names run into them.
        ("LPUART1, GPIOA, microUSB", {"uart", "gpio", "usb"}),
    ],
)
def test_real_peripheral_names_still_match(text: str, expected: Set[str]) -> None:
    assert _types(text) == expected


def test_bom_description_words_are_not_peripherals() -> None:
    profile = EosHardwareAnalyzer().interpret_bom(
        "Ref,Value,Description\nJ1,CONN-2,Cable connector\nU1,LM7805,Adjustable regulator\n"
    )
    assert profile.peripherals == []


@pytest.mark.parametrize("names", [("CANRX", "SPICLK", "ETHRXD0"), ("CAN_RX", "SPI_CLK", "ETH_RXD0")])
def test_eagle_net_names_joined_or_separated(tmp_path: Path, names) -> None:
    pin = '<segment><pinref part="J1" gate="A" pin="1"/></segment>'
    nets = "".join(f'<net name="{n}">{pin}</net>' for n in names)
    sch = tmp_path / "board.sch"
    sch.write_text(
        '<?xml version="1.0"?><eagle version="9.0"><drawing><schematic><parts><part name="J1"/></parts>'
        f"<sheets><sheet><nets>{nets}</nets></sheet></sheets></schematic></drawing></eagle>",
        encoding="utf-8",
    )
    profile = EosHardwareAnalyzer().interpret_eagle(str(sch))
    assert {p.peripheral_type for p in profile.peripherals} == {"can", "spi", "ethernet"}
