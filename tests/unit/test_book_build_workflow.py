# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project
"""book-build.yml must count images and tables correctly when there are none.

``grep -c`` prints ``0`` *and* exits 1 when nothing matches, so
``$(grep -c PATTERN FILE || echo 0)`` captured ``0`` twice, on two lines.
Written to ``$GITHUB_OUTPUT`` that leaves a bare ``0`` line, which the
runner rejects as an invalid output command, so a book with no images or no
tables failed the Validate job and nothing was built.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "book-build.yml"

#: A GITHUB_OUTPUT line is ``name=value`` or the start of ``name<<DELIM``.
OUTPUT_LINE = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*(=|<<)")


def _check_script():
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["validate"]["steps"]
    return next(s for s in steps if s.get("id") == "check")["run"]


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_a_book_without_images_or_tables_writes_valid_outputs(tmp_path):
    book = tmp_path / "docs" / "book"
    book.mkdir(parents=True)
    (book / "book.md").write_text("# Title\n\n## Chapter\n\nText only.\n",
                                  encoding="utf-8")
    script = tmp_path / "check.sh"
    script.write_text(_check_script(), encoding="utf-8", newline="\n")
    output = tmp_path / "github_output"
    output.write_text("", encoding="utf-8")

    # Steps without `shell:` run as `bash -e {0}` on ubuntu runners.
    result = subprocess.run(
        ["bash", "-e", script.name], cwd=tmp_path, capture_output=True,
        text=True, check=False,
        env={**os.environ, "GITHUB_OUTPUT": output.name},
    )

    assert result.returncode == 0, result.stdout + result.stderr
    lines = output.read_text(encoding="utf-8").splitlines()
    bad = [line for line in lines if not OUTPUT_LINE.match(line)]
    assert not bad, f"GITHUB_OUTPUT has lines the runner rejects: {bad!r}"
    assert "images=0" in lines and "tables=0" in lines, lines
