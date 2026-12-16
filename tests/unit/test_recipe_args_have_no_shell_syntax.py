# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Shipped recipes do not rely on a shell to expand their arguments.

PackageBuilder runs each tool directly, so ``-j$(nproc)`` in the littlefs
recipe reached make as written. make rejects it ("the '-j' option requires a
positive integer argument"), so the package could not be built anywhere.
"""

import re
from pathlib import Path

import pytest

import ebuild
from ebuild.packages.recipe import load_recipe

RECIPES = sorted((Path(ebuild.__file__).parent / "recipes").glob("*.yaml"))

#: ``$(nproc)`` and friends. make expands ``$(CROSS_COMPILE)`` itself, but a
#: make variable is upper case by convention and a command is not.
_COMMAND_SUBSTITUTION = re.compile(r"\$\([a-z][^)]*\)|`")


@pytest.mark.parametrize("path", RECIPES, ids=lambda p: p.stem)
def test_no_argument_needs_a_shell(path):
    recipe = load_recipe(path)
    args = recipe.configure_args + recipe.build_args + recipe.install_args
    assert [a for a in args if _COMMAND_SUBSTITUTION.search(a)] == []
