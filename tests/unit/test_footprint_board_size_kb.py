# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The footprint report reads the board.yaml form the guides document.

docs/guides/adding_a_board.md and docs/guides/overlays.md both describe
capacity as ``memory: {flash: {size_kb: 512}}``. That value was dropped
silently and the family's reference part was used: an image too big for the
real board was reported as fitting, followed by "Ready to flash."
"""

import pytest
import yaml

from ebuild.build.footprint import Footprint, board_capacity, over_budget

DOCUMENTED_BOARD = """
board:
  name: "My Custom Board"
  memory:
    flash:
      size_kb: 512
      base: 0x08000000
    ram:
      size_kb: 128
      base: 0x20000000
"""


def test_the_documented_board_yaml_is_read():
    warnings = []
    capacity = board_capacity(
        "stm32f4", yaml.safe_load(DOCUMENTED_BOARD), on_warning=warnings.append
    )
    assert capacity == (512 * 1024, 128 * 1024)
    assert warnings == []


def test_an_image_too_big_for_the_documented_board_is_reported():
    flash, ram = board_capacity("stm32f4", yaml.safe_load(DOCUMENTED_BOARD))
    assert "flash" in over_budget(
        Footprint(text=700 * 1024, data=0, bss=0), flash, ram
    )


@pytest.mark.parametrize("value", ["512K", {"size": "512K"}, {"size_kb": "big"}])
def test_a_size_that_cannot_be_read_is_reported(value):
    warnings = []
    capacity = board_capacity(
        "stm32f4", {"memory": {"flash": value}}, on_warning=warnings.append
    )
    # Still the reference capacity, as before; no longer silently.
    assert capacity == board_capacity("stm32f4")
    assert len(warnings) == 1
    assert "flash" in warnings[0]


def test_an_unknown_generated_size_is_not_a_warning():
    warnings = []
    board_capacity(
        "stm32f4", {"memory": {"flash": 0, "ram": None}}, on_warning=warnings.append
    )
    assert warnings == []
