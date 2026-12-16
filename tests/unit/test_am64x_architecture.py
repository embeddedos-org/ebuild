# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""AM64x is a 64-bit Cortex-A53 part and must not be configured as 32-bit ARM.

The MCU database said ``arch: arm``, so a project for it used arm-none-eabi and
the RTOS platform, without DRAM or PCIe boot support. The SDK table and the
``ebuild new`` board table both use aarch64-linux-gnu for it.
"""

from pathlib import Path

import yaml

from ebuild.eos_ai.eos_config_generator import EosConfigGenerator
from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer
from ebuild.eos_ai.eos_project_generator import EosProjectGenerator
from ebuild.sdk_generator import TARGET_ARCH


def test_am64x_project_is_64_bit_linux() -> None:
    profile = EosHardwareAnalyzer().interpret_text("TI AM64x gateway")
    manifest = EosProjectGenerator().resolve_manifest(profile)
    assert profile.arch == "arm64"
    assert manifest.eos_toolchain == "aarch64-linux-gnu.yaml"
    assert manifest.eos_platform == "linux"
    assert "core/dram_init.c" in manifest.eboot_files


def test_am64x_build_yaml_uses_the_sdk_toolchain(tmp_path: Path) -> None:
    profile = EosHardwareAnalyzer().interpret_text("am64x")
    path = EosConfigGenerator(str(tmp_path)).generate_build_yaml(profile)
    prefix = yaml.safe_load(path.read_text())["toolchain"]["prefix"]
    assert prefix == TARGET_ARCH["am64x"]["triplet"] + "-"
