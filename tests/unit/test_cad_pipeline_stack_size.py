# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A board's stack size must be read in the base it is written in.

Every value was parsed as hex, so ``(stack_size "65536")`` reserved 0x65536
(415,030) bytes. A bare number, the way ``freq_mhz`` is written, was not
matched at all and silently became the 64 KiB default.
"""

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SAMPLE = REPO / "samples" / "eos_reference_board.kicad_pcb"


@pytest.mark.parametrize("written, size", [
    ('"0x8000"', 0x8000),
    ('"65536"', 65536),
    ("32768", 32768),
    ("0x8000", 0x8000),
])
def test_stack_size_is_read_as_written(tmp_path, written, size):
    spec = importlib.util.spec_from_file_location(
        "cad_pipeline", REPO / "tools" / "cad_pipeline.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    text = SAMPLE.read_text(encoding="utf-8")
    assert '(stack_size "0x10000")' in text
    board_file = tmp_path / "board.kicad_pcb"
    board_file.write_text(
        text.replace('(stack_size "0x10000")', f"(stack_size {written})"),
        encoding="utf-8")

    board = tool.parse_kicad_pcb(str(board_file))

    assert board.cpu.stack_size == size
    assert f"_stack_size = {size:#x};" in tool.gen_linker_script(board)
