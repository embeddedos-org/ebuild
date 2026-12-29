# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project
"""EosConfigGenerator writes block-style YAML in insertion order.

Parsing the output back (as the other generator tests do) cannot see key
order or flow style, both of which a reader of the generated file does.
These tests pin the text itself and the returned path.
"""
from ebuild.eos_ai.eos_config_generator import EosConfigGenerator
from ebuild.eos_ai.eos_hw_analyzer import HardwareProfile


def test_build_yaml_text_is_block_style_in_insertion_order(tmp_path):
    profile = HardwareProfile(mcu="DEMO1", arch="arm")

    path = EosConfigGenerator(str(tmp_path)).generate_build_yaml(profile)

    assert path == tmp_path / "build.yaml"
    assert path.read_text() == (
        "project:\n"
        "  name: demo1-firmware\n"
        "  version: 0.1.0\n"
        "backend: cmake\n"
        "toolchain:\n"
        "  compiler: gcc\n"
        "  arch: arm\n"
        "  prefix: arm-none-eabi-\n"
        "cmake:\n"
        "  build_type: Release\n"
        "  defines:\n"
        "    EOS_PLATFORM: rtos\n"
    )


def test_board_yaml_text_is_block_style_in_insertion_order(tmp_path):
    profile = HardwareProfile(mcu="DEMO1", arch="arm")

    path = EosConfigGenerator(str(tmp_path)).generate_board_yaml(profile)

    assert path == tmp_path / "board.yaml"
    assert path.read_text() == (
        "board:\n"
        "  name: demo1\n"
        "  mcu: DEMO1\n"
        "  family: ''\n"
        "  arch: arm\n"
        "  core: ''\n"
        "  vendor: ''\n"
        "  clock_hz: 0\n"
        "  memory:\n"
        "    flash: 0\n"
        "    ram: 0\n"
        "  peripherals: []\n"
        "  features: []\n"
    )


def test_boot_yaml_keeps_layout_order(tmp_path):
    profile = HardwareProfile(mcu="DEMO1", arch="arm", flash_size=1024 * 1024)

    path = EosConfigGenerator(str(tmp_path)).generate_boot_yaml(profile)

    assert path == tmp_path / "boot.yaml"
    regions = [
        line.strip().rstrip(":")
        for line in path.read_text().splitlines()
        if line.startswith("    ") and not line.startswith("      ")
        and line.endswith(":")
    ]
    assert regions == [
        "stage0", "stage1", "bootctl_primary", "bootctl_backup",
        "slot_a", "slot_b",
    ]
