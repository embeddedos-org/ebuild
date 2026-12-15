# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A boot layout must never contain a region of zero or negative size.

generate_boot_yaml reserves at least 8 KB for stage0, flash/8 for stage1 and
two 4 KB boot-control blocks, then splits what is left into two slots. Below
about 18 KB of flash nothing is left, so an 8 KB ATtiny85 got slot_a size
-4608 (16 KB: -1024). The validator only checked that slot_a was present, so
validate_all still reported PASS for that layout.
"""

import pytest
import yaml

from ebuild.eos_ai.eos_config_generator import EosConfigGenerator
from ebuild.eos_ai.eos_hw_analyzer import HardwareProfile
from ebuild.eos_ai.eos_validator import EosConfigValidator


def _profile(flash_size):
    profile = HardwareProfile()
    profile.mcu = "ATTINY85"
    profile.arch = "avr"
    profile.flash_size = flash_size
    return profile


@pytest.mark.parametrize("flash_size", [8 * 1024, 16 * 1024])
def test_generator_refuses_flash_too_small_for_ab_slots(tmp_path, flash_size):
    generator = EosConfigGenerator(str(tmp_path))

    with pytest.raises(ValueError, match=str(flash_size)) as excinfo:
        generator.generate_boot_yaml(_profile(flash_size))

    # 18726 bytes is the smallest flash that leaves both slots > 0 bytes.
    assert "minimum 18726 bytes" in str(excinfo.value)

    assert not (tmp_path / "boot.yaml").exists()


def test_generator_layout_for_1mb_part_is_unchanged(tmp_path):
    path = EosConfigGenerator(str(tmp_path)).generate_boot_yaml(_profile(1024 * 1024))
    layout = yaml.safe_load(path.read_text())["boot"]["layout"]

    assert {name: region["size"] for name, region in layout.items()} == {
        "stage0": 16384,
        "stage1": 65536,
        "bootctl_primary": 4096,
        "bootctl_backup": 4096,
        "slot_a": 479232,
        "slot_b": 479232,
    }
    assert layout["slot_b"]["offset"] == "0x8b000"


_BOOT_YAML = """\
boot:
  board: demo
  flash_size: 1048576
  layout:
    stage0: {{offset: "0x0", size: 16384}}
    stage1: {{offset: "0x4000", size: 65536}}
    bootctl_primary: {{offset: "0x14000", size: 4096}}
    bootctl_backup: {{offset: "0x15000", size: 4096}}
    slot_a: {{offset: "0x16000", size: {slot_size}}}
    slot_b: {{offset: "0x8b000", size: 479232}}
  policy:
    max_boot_attempts: 3
  image:
    hash_algo: sha256
    sign_algo: ed25519
"""


def _write_boot(tmp_path, slot_size):
    (tmp_path / "boot.yaml").write_text(
        _BOOT_YAML.format(slot_size=slot_size), encoding="utf-8"
    )


@pytest.mark.parametrize("slot_size", ["-4608", "0", '"big"'])
def test_validator_flags_non_positive_region_size(tmp_path, slot_size):
    _write_boot(tmp_path, slot_size)

    result = EosConfigValidator().validate_all(str(tmp_path))

    assert not result.valid
    assert "layout.slot_a.size" in {e.field for e in result.errors}


def test_validator_passes_valid_layout(tmp_path):
    _write_boot(tmp_path, "479232")

    result = EosConfigValidator().validate_all(str(tmp_path))

    assert result.valid
    assert not [e for e in result.errors if e.file == "boot.yaml"]


@pytest.mark.parametrize("old, new", [
    # boot.schema.yaml: bootctl sizes default to 4096 ...
    ('bootctl_primary: {offset: "0x14000", size: 4096}',
     'bootctl_primary: {offset: "0x14000"}'),
    # ... and slot_b may be absent (single-slot).
    ('slot_b: {offset: "0x8b000", size: 479232}', "slot_b: ~"),
])
def test_validator_accepts_regions_the_schema_lets_omit_a_size(tmp_path, old, new):
    _write_boot(tmp_path, "479232")
    path = tmp_path / "boot.yaml"
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")

    result = EosConfigValidator().validate_all(str(tmp_path))

    assert not [e for e in result.errors if e.file == "boot.yaml"]


def test_build_reports_too_small_flash_without_a_traceback(tmp_path, monkeypatch):
    from click.testing import CliRunner

    from ebuild.cli.commands import cli

    monkeypatch.chdir(tmp_path)
    (tmp_path / "hw.txt").write_text("ATtiny85 with 8KB flash\n", encoding="utf-8")

    result = CliRunner().invoke(cli, [
        "build", "--board", "attiny85", "--hardware", "hw.txt",
        "--build-dir", str(tmp_path / "_build"),
    ])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), result.exception
    assert "too small for the eboot A/B layout" in result.output
