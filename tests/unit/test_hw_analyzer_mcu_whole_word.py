# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""MCU keys that begin ordinary words or other part numbers match whole words.

interpret_text() looked each MCU_DATABASE key up as a plain substring. Two
keys are also the start of something else:

* "atom" (Intel Atom, x86) is in "atomic" and "anatomy", so a description
  mentioning atomic operations was reported as an x86 Atom design.
* "am33" (Panasonic AM33, MN103) is the start of TI's AM335x Sitara parts,
  so a BeagleBone's "AM3358" was given the MN103 architecture and toolchain.
"""

import pytest

from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer


@pytest.mark.parametrize(
    "text",
    [
        "Ring buffer uses atomic operations",
        "The anatomy of a sensor node",
        "BeagleBone Black: TI AM3358 Sitara, 512MB DDR3",
        "AM335x based gateway",
    ],
)
def test_word_containing_a_key_is_not_that_mcu(text: str) -> None:
    profile = EosHardwareAnalyzer().interpret_text(text)

    assert profile.mcu == ""
    assert profile.arch == ""


@pytest.mark.parametrize(
    "text, mcu, arch",
    [
        ("Intel Atom E3940 board", "ATOM", "x86"),
        ("CPU: atom", "ATOM", "x86"),
        ("Panasonic AM33 core", "AM33", "mn103"),
        ("am33/2 controller", "AM33", "mn103"),
    ],
)
def test_whole_word_key_still_matches(text: str, mcu: str, arch: str) -> None:
    profile = EosHardwareAnalyzer().interpret_text(text)

    assert profile.mcu == mcu
    assert profile.arch == arch


def test_whole_word_rule_does_not_hide_another_mcu_in_the_text() -> None:
    profile = EosHardwareAnalyzer().interpret_text(
        "STM32F407 with atomic counters"
    )

    assert profile.mcu == "STM32F4"
    assert profile.arch == "arm"
