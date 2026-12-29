# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project
"""The nightly package-registry check must look at the recipes that exist.

It scanned ``recipes``, a directory this repository does not have (the
recipes live in ``ebuild/recipes``). ``PackageRegistry.add_search_path``
ignores a missing directory, so the job printed ``Recipes found: 0`` and
passed every night: a check that could not fail and checked nothing.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "nightly.yml"


def _registry_script():
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["lockfile-check"]["steps"]
    step = next(s for s in steps if s.get("name") == "Validate package pipeline")
    match = re.fullmatch(r'\s*python -c "(.*)"\s*', step["run"], re.S)
    assert match, "the step is no longer a single `python -c \"...\"` call"
    return match.group(1)


def _run(script, cwd):
    return subprocess.run(
        [sys.executable, "-c", script],
        cwd=cwd, capture_output=True, text=True, check=False,
        # The step prints a check mark; the runner's stdout is UTF-8.
        env={**os.environ, "PYTHONPATH": str(REPO), "PYTHONIOENCODING": "utf-8"},
    )


def test_the_check_loads_every_recipe_in_the_repository():
    recipes = sorted((REPO / "ebuild" / "recipes").glob("*.y*ml"))
    assert recipes, "the repository should ship package recipes"

    result = _run(_registry_script(), REPO)

    assert result.returncode == 0, result.stdout + result.stderr
    assert f"Recipes found: {len(recipes)}" in result.stdout, result.stdout


def test_the_check_fails_when_it_finds_no_recipes(tmp_path):
    result = _run(_registry_script(), tmp_path)

    assert result.returncode != 0, (
        "a registry check that finds no recipes must fail, not pass:\n"
        + result.stdout
    )
