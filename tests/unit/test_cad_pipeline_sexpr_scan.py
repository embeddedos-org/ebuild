# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""_sexpr_body() in tools/cad_pipeline.py finds the same blocks as before.

The scan now jumps between syntax characters with a regex instead of
stepping through every character. These tests hold it to the character-by-
character scan it replaced, on the sample board and on random input full of
nesting, quotes, escapes and unbalanced blocks.
"""

import importlib.util
import random
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "cad_pipeline.py"
SAMPLE = REPO / "samples" / "eos_reference_board.kicad_pcb"

_spec = importlib.util.spec_from_file_location("cad_pipeline_sexpr", TOOL)
cad_pipeline = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cad_pipeline)


def _reference_sexpr_body(content, head):
    """The character-by-character scan _sexpr_body() used before."""
    bodies = []
    for m in re.finditer(r"\(" + re.escape(head) + r"(?![A-Za-z0-9_])", content):
        i = m.end()
        start = i
        depth = 1
        in_str = False
        while i < len(content) and depth:
            c = content[i]
            if in_str:
                if c == "\\":
                    i += 1
                elif c == '"':
                    in_str = False
            elif c == '"':
                in_str = True
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
            i += 1
        if depth == 0:
            bodies.append(content[start:i - 1])
    return bodies


def test_sample_board_blocks_are_unchanged():
    content = SAMPLE.read_text(encoding="utf-8")
    for head in ("eos_cpu", "eos_memory", "eos_peripheral", "eos_board"):
        assert cad_pipeline._sexpr_body(content, head) == _reference_sexpr_body(
            content, head
        )


def test_quoted_parens_and_escapes():
    content = (
        '(eos_cpu (arch "aarch64") (name "a ) b") (esc "q\\" ) still") (x 1))'
        '(eos_cpu (tail "\\\\") (n 2))'
        '(eos_cpu "unterminated ('
    )
    assert cad_pipeline._sexpr_body(content, "eos_cpu") == [
        ' (arch "aarch64") (name "a ) b") (esc "q\\" ) still") (x 1)',
        ' (tail "\\\\") (n 2)',
    ]
    assert cad_pipeline._sexpr_body(content, "eos_cpu") == _reference_sexpr_body(
        content, "eos_cpu"
    )


def test_random_input_matches_reference_scan():
    rng = random.Random(20261217)
    alphabet = ['(', ')', '"', '\\', ' ', 'a', '\n', '(eos_cpu', '(eos_cpux', ')']
    for _ in range(3000):
        content = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 60)))
        assert cad_pipeline._sexpr_body(content, "eos_cpu") == _reference_sexpr_body(
            content, "eos_cpu"
        ), content
