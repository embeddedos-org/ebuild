# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""An I2S part found in the component database must enable audio.

ComponentDB records the MAX98357A amplifier and SPH0645 microphone with
peripheral type "i2s", and the analyzer copies that type into the profile.
HardwareProfile.get_eos_enables() had no entry for "i2s", so a BOM whose only
audio parts were these produced no enable at all: the generated eos_config.h
set EOS_ENABLE_AUDIO to 0 for a board with an I2S amplifier on it.
"""

from ebuild.eos_ai.eos_hw_analyzer import (
    EosHardwareAnalyzer,
    HardwareProfile,
    PeripheralInfo,
)


def test_i2s_peripheral_enables_audio() -> None:
    profile = HardwareProfile(
        peripherals=[PeripheralInfo(name="MAX98357A", peripheral_type="i2s")]
    )

    assert profile.get_eos_enables() == {"EOS_ENABLE_AUDIO": True}


def test_bom_with_i2s_amplifier_and_microphone_enables_audio() -> None:
    bom = "Reference,Value\nU1,STM32F407VGT6\nU3,MAX98357A\nMK1,SPH0645LM4H\n"

    profile = EosHardwareAnalyzer().interpret_bom(bom)

    assert any(p.peripheral_type == "i2s" for p in profile.peripherals)
    assert profile.get_eos_enables().get("EOS_ENABLE_AUDIO") is True
    assert profile.to_dict()["eos_enables"].get("EOS_ENABLE_AUDIO") is True
