# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A part found in the component database enables its own EoS flag.

ComponentDB records, for every part, the EOS_ENABLE_* flag it needs
(ComponentInfo.eos_enable): EOS_ENABLE_FLASH for a W25Q128, EOS_ENABLE_GNSS
for a NEO-M8N. The analyzer typed each part by its bus ("spi", "uart") and
get_eos_enables() only mapped that bus, so the part's own flag was never
set and the generated configs built without the flash or GNSS service.
"""

from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer

_BOM = (
    "Reference,Value\n"
    "U1,STM32F407VG\n"
    "U2,W25Q128JV\n"
    "U3,NEO-M8N\n"
)


def test_bom_part_enables_its_database_flag_and_its_bus():
    enables = EosHardwareAnalyzer().interpret_bom(_BOM).get_eos_enables()

    assert enables.get("EOS_ENABLE_FLASH") is True
    assert enables.get("EOS_ENABLE_GNSS") is True
    # The bus the part sits on is still enabled.
    assert enables.get("EOS_ENABLE_SPI") is True
    assert enables.get("EOS_ENABLE_UART") is True


def test_text_file_part_enables_its_database_flag(tmp_path):
    design = tmp_path / "design.txt"
    design.write_text("STM32F407 with a W25Q64 for logs\n", encoding="utf-8")

    enables = EosHardwareAnalyzer().interpret_file(str(design)).get_eos_enables()

    assert enables.get("EOS_ENABLE_FLASH") is True


def test_part_without_a_database_flag_adds_nothing_extra():
    # Power parts carry no eos_enable; only their bus is enabled.
    enables = EosHardwareAnalyzer().interpret_bom("U4,MAX17048\n").get_eos_enables()

    assert enables == {"EOS_ENABLE_I2C": True}
