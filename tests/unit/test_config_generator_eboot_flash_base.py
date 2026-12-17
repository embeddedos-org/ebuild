# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""boot.yaml must put flash where the paired eBoot board port puts it.

_flash_base_for() knew only nRF, RP2040, ESP32 and SAM D and gave every other
MCU STM32's 0x08000000. The eBoot board ports for m68k, PowerPC, MIPS, x86,
SuperH, StrongARM and the rest define a different *_FLASH_BASE, so the
generated layout addressed flash that is not there.
"""

import pytest
import yaml

from ebuild.eos_ai.eos_config_generator import EosConfigGenerator
from ebuild.eos_ai.eos_hw_analyzer import HardwareProfile


@pytest.mark.parametrize("mcu, arch, expected", [
    ("MC68000", "m68k", "0xFFE00000"),       # board_m68k.h
    ("MPC8540", "powerpc", "0xFF000000"),    # board_powerpc.h
    ("AR9331", "mips", "0x1FC00000"),        # board_mips.h
    ("I386", "x86", "0xFFF00000"),           # board_x86.h
    ("SH7750", "sh", "0x00000000"),          # board_sh4.h
    ("SA1110", "arm", "0x00000000"),         # board_strongarm.h
    ("TMS570", "arm", "0x00200000"),         # board_cortex_r5.h
    ("QEMU_ARM64", "arm64", "0x00000000"),   # board_qemu_arm64.h
    ("RISCV64_VIRT", "riscv64", "0x20000000"),  # board_riscv64_virt.h
    ("BCM2711", "arm64", "0x00000000"),      # board_rpi4.c
    ("X86_64_EFI", "x86_64", "0x00000000"),  # board_x86_64_efi.c
    ("STM32F4", "arm", "0x08000000"),        # board_stm32f4.h, unchanged
])
def test_boot_yaml_flash_base_matches_eboot_board(tmp_path, mcu, arch, expected):
    profile = HardwareProfile(mcu=mcu, arch=arch, flash_size=1024 * 1024)
    path = EosConfigGenerator(str(tmp_path)).generate_boot_yaml(profile)

    boot = yaml.safe_load(path.read_text())["boot"]

    assert boot["flash_base"] == expected
