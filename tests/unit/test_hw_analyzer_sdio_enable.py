# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""An SDIO / SDMMC peripheral enables EOS_ENABLE_SDIO.

PERIPHERAL_KEYWORDS detects "sdio" and "sdmmc" as an "sdio" peripheral, but
get_eos_enables() had no entry for that type, so the flag was never set.
eos defaults EOS_ENABLE_SDIO to 0 (include/eos/eos_config.h), which compiles
the SD card HAL out of a design that has an SD card.
"""

import pytest

from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer


@pytest.mark.parametrize("text", [
    "STM32F407 with a microSD card slot on SDIO",
    "STM32H7 board, SD card on SDMMC1",
])
def test_sdio_peripheral_enables_its_flag(text):
    profile = EosHardwareAnalyzer().interpret_text(text)

    assert profile.has_peripheral("sdio")
    assert profile.get_eos_enables().get("EOS_ENABLE_SDIO") is True
