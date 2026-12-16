# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""EosConfigValidator must report a value of the wrong type, not crash on it.

``flash_size: 1MB`` is a string in YAML, so ``flash_size <= 0`` raised
TypeError and ``ebuild generate-boot`` printed "Generation failed: '<=' not
supported between instances of 'str' and 'int'" instead of naming the field.
"""

from pathlib import Path

import pytest

from ebuild.eos_ai.eos_validator import EosConfigValidator

_SLOTS = "{slot_a: {size: 1}, slot_b: {size: 1}}"


@pytest.mark.parametrize(
    "body, field",
    [
        ("flash_size: 1MB", "flash_size"),
        ("flash_size: 1024, layout: [slot_a]", "layout"),
        (f"flash_size: 1024, layout: {_SLOTS}, policy: strict", "policy"),
        (
            f"flash_size: 1024, layout: {_SLOTS}, policy: {{max_boot_attempts: three}}",
            "policy.max_boot_attempts",
        ),
        (f"flash_size: 1024, layout: {_SLOTS}, image: sha256", "image"),
    ],
)
def test_boot_yaml_wrong_types_are_errors(tmp_path: Path, body: str, field: str) -> None:
    path = tmp_path / "boot.yaml"
    path.write_text(f"boot: {{board: demo, {body}}}\n", encoding="utf-8")
    result = EosConfigValidator().validate_boot(str(path))
    assert not result.valid
    assert field in [e.field for e in result.errors]


@pytest.mark.parametrize(
    "memory, field",
    [("{flash: 1MB, ram: 1024}", "memory.flash"), ("{flash: 1, ram: 64K}", "memory.ram"),
     ("512", "memory")],
)
def test_board_yaml_wrong_types_are_errors(tmp_path: Path, memory: str, field: str) -> None:
    path = tmp_path / "board.yaml"
    path.write_text(f"board: {{name: demo, arch: arm, memory: {memory}}}\n", encoding="utf-8")
    result = EosConfigValidator().validate_board(str(path))
    assert [e.field for e in result.errors] == [field]


def test_valid_boot_yaml_is_still_accepted(tmp_path: Path) -> None:
    path = tmp_path / "boot.yaml"
    path.write_text(
        f"boot: {{board: demo, flash_size: 0x100000, layout: {_SLOTS},"
        " policy: {max_boot_attempts: 3}}\n",
        encoding="utf-8",
    )
    result = EosConfigValidator().validate_boot(str(path))
    assert (result.valid, result.warnings) == (True, [])
