# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project
"""Every source the generated eboot CMakeLists.txt names must be in the project.

eBoot moved the boot log from stage1/boot_log.c to core/boot_log.c
(eBoot #49), but the generator still listed stage1/boot_log.c in the
eboot_stage1 library and never copied core/boot_log.c. Every project made
by ``ebuild generate-project`` then stopped at the CMake configure step
with "Cannot find source file: stage1/boot_log.c".
"""
import re
from pathlib import Path

from ebuild.eos_ai.eos_hw_analyzer import HardwareProfile
from ebuild.eos_ai.eos_project_generator import EosProjectGenerator

# The parts of the eBoot tree the generator copies from, as eBoot lays it
# out today: the boot log lives in core/, and stage1/ has no boot_log.c.
_EBOOT_FILES = [
    "hal/hal_core.c",
    "hal/board_registry.c",
    "include/eboot/types.h",
    "stage0/reset_entry.c",
    "stage1/main.c",
    "stage1/boot_scan.c",
    "stage1/boot_select.c",
    "stage1/jump_app.c",
    "stage1/reset_entry.c",
    "core/boot_log.c",
    "boards/stm32f4/board_stm32f4.c",
    *EosProjectGenerator.EBOOT_CORE_ALWAYS,
    *EosProjectGenerator.EBOOT_CORE_CONDITIONAL,
]


def _fake_eboot(root: Path) -> Path:
    for rel in _EBOOT_FILES:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("/* stub */\n", encoding="utf-8")
    return root


def test_generated_eboot_cmake_names_only_copied_sources(tmp_path):
    gen = EosProjectGenerator(eboot_repo=str(_fake_eboot(tmp_path / "eboot")))
    profile = HardwareProfile(mcu="stm32f4", arch="arm", core="cortex-m4")
    manifest = gen.resolve_manifest(profile)

    out = tmp_path / "project" / "eboot"
    gen._copy_eboot(manifest, out)
    cmake = gen._generate_eboot_cmake(manifest, profile)

    listed = re.findall(r"^\s*([\w/]+\.c)\s*$", cmake, re.MULTILINE)
    assert "stage1/main.c" in listed  # the pattern does see the source lists
    missing = [src for src in listed if not (out / src).is_file()]
    assert missing == []
    assert "core/boot_log.c" in listed
