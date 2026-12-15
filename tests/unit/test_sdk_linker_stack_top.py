# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The generated MCU linker script must put the initial stack at the SRAM top.

Cortex-M stacks are full-descending and the reset handler loads SP from
``_estack``. The generated script defined it as ``._stack : { . = ALIGN(8);
_estack = .; } > SRAM`` -- the first address after .bss -- so the stack grew
down into .bss/.data and the rest of SRAM went unused. eBoot's own board
scripts (core/eboot/boards/*/*.ld) define it as the end of RAM.
"""

import os

import pytest

from ebuild.sdk_generator import TARGET_ARCH, generate_sdk

MCU_TARGETS = sorted(t for t, info in TARGET_ARCH.items() if info["class"] == "mcu")


def test_there_are_mcu_targets_to_check():
    assert MCU_TARGETS, "no MCU targets in TARGET_ARCH; the test below is vacuous"


@pytest.mark.parametrize("target", MCU_TARGETS)
def test_estack_is_the_top_of_sram(tmp_path, target):
    sdk_dir = generate_sdk(target, str(tmp_path))
    ld_path = os.path.join(sdk_dir, "eboot", "eboot_" + target + ".ld")
    with open(ld_path) as f:
        lines = [line.strip() for line in f]

    estack = [line for line in lines if "_estack" in line]
    assert estack == ["_estack = ORIGIN(SRAM) + LENGTH(SRAM);"]
