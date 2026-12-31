# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A design whose MCU is not recognised still needs usable names.

``generate_board_yaml`` and ``generate_boot_yaml`` fall back to a "custom"
name, but build.yaml got ``name: -firmware`` and eos_product_config.h an empty
``EOS_PRODUCT_NAME``.
"""

from pathlib import Path

import yaml

from ebuild.eos_ai.eos_config_generator import EosConfigGenerator
from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer


def test_unknown_mcu_gets_a_custom_project_name(tmp_path: Path) -> None:
    profile = EosHardwareAnalyzer().interpret_text("sensor board with I2C")
    assert profile.mcu == ""
    outputs = EosConfigGenerator(str(tmp_path)).generate_all(profile)

    build = yaml.safe_load(outputs["build"].read_text(encoding="utf-8"))
    assert build["project"]["name"] == "custom-firmware"
    header = outputs["eos_config"].read_text(encoding="utf-8")
    assert '#define EOS_PRODUCT_NAME    "custom"' in header
    assert header.startswith("/* Auto-generated EoS product config for custom */")


def test_known_mcu_names_are_unchanged(tmp_path: Path) -> None:
    profile = EosHardwareAnalyzer().interpret_text("nRF52840 sensor board")
    outputs = EosConfigGenerator(str(tmp_path)).generate_all(profile)

    build = yaml.safe_load(outputs["build"].read_text(encoding="utf-8"))
    assert build["project"]["name"] == "nrf52840-firmware"
    assert '#define EOS_PRODUCT_NAME    "nrf52840"' in outputs["eos_config"].read_text()
