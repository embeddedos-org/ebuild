# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``generate-project --config`` reads a board.yaml that the developer may have edited."""

from ebuild.cli.commands import _load_profile_from_board_yaml


def test_board_yaml_is_read_as_utf8(tmp_path):
    """"\u5de5" encodes to bytes cp1252 does not define; "\u00f6" to ones it misreads."""
    board = tmp_path / "board.yaml"
    board.write_bytes(
        "# \u5de5\u5382\nboard:\n  mcu: STM32F4\n  vendor: W\u00f6lfel\n".encode("utf-8"))

    profile = _load_profile_from_board_yaml(str(board))

    assert profile.mcu == "STM32F4"
    assert profile.vendor == "W\u00f6lfel"
