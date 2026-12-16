# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The generated README must state the real flash and RAM size.

Sizes were rounded down to whole megabytes, so a part with 1536 KB of flash
was documented as having 1 MB.
"""

import pytest

from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer
from ebuild.eos_ai.eos_project_generator import EosProjectGenerator


@pytest.mark.parametrize(
    "size, shown",
    [
        (1536 * 1024, "1536 KB"),
        (2560 * 1024, "2560 KB"),
        (1536, "1536 B"),
        (512 * 1024, "512 KB"),
        (2 * 1024 * 1024, "2 MB"),
        (512, "512 B"),
        (0, "—"),
    ],
)
def test_readme_flash_size(size: int, shown: str) -> None:
    profile = EosHardwareAnalyzer().interpret_text("STM32F407 board")
    profile.flash_size = size
    generator = EosProjectGenerator()
    readme = generator._generate_project_readme(
        generator.resolve_manifest(profile), profile, "out"
    )
    row = next(line for line in readme.splitlines() if line.startswith("| Flash |"))
    assert shown in [cell.strip() for cell in row.split("|")]
