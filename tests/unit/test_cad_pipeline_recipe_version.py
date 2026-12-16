# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The generated recipe must carry the board revision as written.

The revision was written unquoted, so YAML read ``1.10`` as the number 1.1 and
a date, KiCad's usual revision, as a date object.
"""

import importlib.util
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
SAMPLE = REPO / "samples" / "eos_reference_board.kicad_pcb"


@pytest.mark.parametrize("revision", ["1.0", "1.10", "2026-05-01", "B", "A: proto"])
def test_the_revision_survives_a_yaml_load(tmp_path, revision):
    spec = importlib.util.spec_from_file_location(
        "cad_pipeline", REPO / "tools" / "cad_pipeline.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    text = SAMPLE.read_text(encoding="utf-8")
    assert '(rev "1.0")' in text
    board_file = tmp_path / "board.kicad_pcb"
    board_file.write_text(
        text.replace('(rev "1.0")', f'(rev "{revision}")'), encoding="utf-8")

    recipe = yaml.safe_load(
        tool.gen_recipe_yaml(tool.parse_kicad_pcb(str(board_file))))

    assert recipe["recipe"]["version"] == revision
