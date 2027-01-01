# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""board.yaml sizes written with a unit, as the EoS board files write them.

core/eos/boards/stm32h743.yaml says ``flash: 2048K`` and ``ram: 1024K``. A
board.yaml in that spelling was read as "no size given", so the family's
reference part was reported and enforced instead: an STM32F401 board with
``flash: 256K`` was measured against the F407's 1 MB and an image that did
not fit was reported as "Ready to flash."
"""

import pytest

from ebuild.build.footprint import board_capacity


@pytest.mark.parametrize(
    "text, expected",
    [
        ("256K", 256 * 1024),
        ("2048k", 2048 * 1024),
        ("512KB", 512 * 1024),
        ("512 KiB", 512 * 1024),
        ("1M", 1024 * 1024),
        ("2MB", 2 * 1024 * 1024),
        ("1G", 1024 * 1024 * 1024),
    ],
)
def test_a_size_with_a_unit_is_read(text, expected):
    assert board_capacity(None, {"memory": {"flash": text}})[0] == expected


def test_a_smaller_part_is_measured_against_its_own_flash():
    cfg = {"memory": {"flash": "256K", "ram": "64K"}}
    assert board_capacity("stm32f4", cfg) == (256 * 1024, 64 * 1024)


@pytest.mark.parametrize("text", ["0K", "256KB SRAM", "K", "1.5M", "256X"])
def test_other_text_is_still_not_a_capacity(text):
    assert board_capacity(None, {"memory": {"flash": text}}) == (None, None)
