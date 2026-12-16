# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Characterize how boot.yaml addresses reach the header and linker fragment."""

from pathlib import Path
from typing import Tuple

import pytest

from ebuild.eos_ai.eos_boot_integrator import EosBootIntegrator


def _generate(tmp_path: Path, boot_yaml: str) -> Tuple[str, str]:
    source = tmp_path / "boot.yaml"
    source.write_text(boot_yaml)
    outputs = EosBootIntegrator(str(tmp_path / "out")).generate_from_boot_yaml(str(source))
    return outputs["flash_layout_h"].read_text(), outputs["linker_fragment"].read_text()


@pytest.mark.parametrize(
    "base, offset",
    [
        ('"0x10000000"', '"0x4000"'),  # quoted hex text, as ebuild writes it
        ('"10000000"', '"4000"'),      # text without 0x is still read as hex
        ("0x10000000", "0x4000"),      # unquoted: YAML already gives a number
        ("268435456", "16384"),        # unquoted decimal stays decimal
    ],
)
def test_text_and_number_addresses(tmp_path: Path, base: str, offset: str) -> None:
    header, linker = _generate(tmp_path, f"""\
boot:
  flash_base: {base}
  layout:
    stage1: {{offset: {offset}, size: 65536}}
""")
    assert "#define EBOOT_FLASH_BASE        0x10000000\n" in header
    assert "#define EBOOT_STAGE1_OFFSET  0x4000\n" in header
    assert "#define EBOOT_STAGE1_ADDR    (0x10000000 + 0x4000)\n" in header
    assert "#define EBOOT_STAGE1_SIZE    65536\n" in header
    assert "(rx) : ORIGIN = 0x10004000, LENGTH = 65536\n" in linker


def test_defaults(tmp_path: Path) -> None:
    header, linker = _generate(tmp_path, "boot:\n  layout:\n    slot_a: {size: 1024}\n")
    assert "#define EBOOT_FLASH_BASE        0x8000000\n" in header
    assert "#define EBOOT_SLOT_A_OFFSET  0x0\n" in header
    assert "(rw) : ORIGIN = 0x8000000, LENGTH = 1024\n" in linker


def test_text_that_is_not_hex_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        _generate(tmp_path, "boot:\n  flash_base: flash\n")
