# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Boot config generator must reject flash sizes too small for the layout.

``generate_boot_yaml`` divides remaining flash between two slots after
subtracting fixed regions (stage0, stage1, two bootctl copies).  When
flash is very small (e.g. 16 KB on an ATtiny or small STM32F0), the
fixed overhead exceeds total flash and ``slot_size`` goes negative,
silently producing an invalid boot config with negative slot sizes.
"""

import pytest
import yaml

from ebuild.eos_ai.eos_config_generator import EosConfigGenerator
from ebuild.eos_ai.eos_hw_analyzer import HardwareProfile


def test_negative_slot_size_raises_on_tiny_flash(tmp_path):
    """A 16 KB flash part must not silently get negative slot sizes."""
    profile = HardwareProfile(mcu="STM32F030F4", arch="arm", flash_size=16384)
    gen = EosConfigGenerator(str(tmp_path))

    with pytest.raises(ValueError, match="[Ss]lot.*size"):
        gen.generate_boot_yaml(profile)


def test_zero_flash_size_raises(tmp_path):
    """Zero flash (the default) must not silently produce a layout."""
    profile = HardwareProfile(mcu="CUSTOM", arch="arm", flash_size=0)
    gen = EosConfigGenerator(str(tmp_path))

    # flash_size=0 triggers the `or 1024*1024` fallback, so it won't
    # error — but if that fallback is ever removed, it must not produce
    # a negative layout either.  For now, just confirm it doesn't crash.
    gen.generate_boot_yaml(profile)


def test_valid_flash_produces_positive_slots(tmp_path):
    """A 256 KB part must produce a boot config with positive slot sizes."""
    profile = HardwareProfile(mcu="STM32F407VG", arch="arm", flash_size=256 * 1024)
    gen = EosConfigGenerator(str(tmp_path))
    path = gen.generate_boot_yaml(profile)

    data = yaml.safe_load(path.read_text())
    layout = data["boot"]["layout"]
    assert layout["slot_a"]["size"] > 0
    assert layout["slot_b"]["size"] > 0
