# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""MCU names written with a hyphen must match their database entry.

MCU_DATABASE keys are spelled without hyphens ("esp32c3", "esp32s3"), but
people write "ESP32-C3" and "ESP32-S3". interpret_text matched keys as plain
substrings, so those descriptions only contained "esp32" and were reported
as the original ESP32 (xtensa lx6) -- wrong architecture for the RISC-V C3
and wrong core for the S3.
"""

import pytest

from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer


@pytest.mark.parametrize(
    "description, mcu, arch, core",
    [
        ("ESP32-C3 board", "ESP32C3", "riscv32", "rv32imc"),
        ("ESP32-C3", "ESP32C3", "riscv32", "rv32imc"),
        ("esp32c3 board", "ESP32C3", "riscv32", "rv32imc"),
        ("ESP32-S3 dev kit", "ESP32S3", "xtensa", "xtensa-lx7"),
        ("ESP32-S3-WROOM-1 module", "ESP32S3", "xtensa", "xtensa-lx7"),
        ("plain ESP32 board", "ESP32", "xtensa", "lx6"),
    ],
)
def test_hyphenated_esp32_variants_are_detected(description, mcu, arch, core):
    profile = EosHardwareAnalyzer().interpret_text(description)

    assert (profile.mcu, profile.arch, profile.core) == (mcu, arch, core)


@pytest.mark.parametrize(
    "description, mcu",
    [
        # A hyphenated board suffix must not change the detected part.
        ("STM32F4-Discovery board", "STM32F4"),
        ("nRF52840-DK with BLE", "NRF52840"),
        # Keys containing "_" still match as written.
        ("SiFive_E core", "SIFIVE_E"),
        ("AM335x_PRU firmware", "AM335X_PRU"),
        # Joining "v850-elf" gives "v850elf", which contains the longer key
        # "v850e" -- but only by cutting "elf" in half. Still a V850.
        ("Renesas V850 board built with v850-elf-gcc", "V850"),
        ("V850-EVAL board", "V850"),
    ],
)
def test_other_descriptions_are_unaffected(description, mcu):
    assert EosHardwareAnalyzer().interpret_text(description).mcu == mcu


def test_peripherals_still_detected_alongside_hyphenated_mcu():
    profile = EosHardwareAnalyzer().interpret_text("ESP32-C3 with I2C sensor")

    assert profile.mcu == "ESP32C3"
    assert "i2c" in [p.peripheral_type for p in profile.peripherals]
