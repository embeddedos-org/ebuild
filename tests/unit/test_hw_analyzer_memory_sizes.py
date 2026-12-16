# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Memory sizes and clocks must be read as written.

``(\\d+)`` matched from the digits after a decimal point, so "1.5MB flash" was
5 MB, "2.5MB SRAM" 5 MB and "8.5 MHz" 5 MHz. "Flash: 512KB", the usual form in
a datasheet, was not read at all and the boot layout silently assumed 1 MB;
"Flash: 512KB RAM: 128KB" reported 512 KB of RAM.
"""

import pytest

from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer

KB = 1024
MB = 1024 * 1024


@pytest.mark.parametrize(
    "text, flash, ram",
    [
        ("STM32F413 with 1.5MB flash and 320KB RAM", 1536 * KB, 320 * KB),
        ("2.5 MB internal SRAM", 0, 2560 * KB),
        ("Flash: 512KB, RAM: 128KB", 512 * KB, 128 * KB),
        ("Flash: 512KB RAM: 128KB", 512 * KB, 128 * KB),
        ("Flash memory = 2 MB\nSRAM size: 192 kB", 2 * MB, 192 * KB),
        ("Flash: 1.5MB", 1536 * KB, 0),
        ("1 MiB flash, 256 KiB RAM", MB, 256 * KB),
        # Already worked; must keep working.
        ("1MB flash, 256KB RAM", MB, 256 * KB),
        ("2MB SPI flash and 64KB internal SRAM", 2 * MB, 64 * KB),
        ("512K flash 64K ram", 512 * KB, 64 * KB),
        ("8MB SDRAM", 0, 0),
        ("no sizes: flash, RAM", 0, 0),
    ],
)
def test_memory_sizes(text: str, flash: int, ram: int) -> None:
    profile = EosHardwareAnalyzer().interpret_text(text)
    assert (profile.flash_size, profile.ram_size) == (flash, ram)


@pytest.mark.parametrize(
    "text, hertz", [("168 MHz", 168_000_000), ("8.5MHz", 8_500_000), ("13.56 MHz", 13_560_000)]
)
def test_clock(text: str, hertz: int) -> None:
    clock = EosHardwareAnalyzer().interpret_text(text).clock_hz
    assert clock == hertz
    assert isinstance(clock, int)
