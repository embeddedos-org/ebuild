# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A bare ``compiler:`` key under ``toolchain:`` means the default compiler.

YAML loads it as None. With ``target:`` set that already meant gcc; without
one, it ended `ebuild build` in an AttributeError traceback.
"""

import pytest

from ebuild.build.toolchain import resolve_toolchain
from ebuild.core.config import load_config


@pytest.mark.parametrize("value", ["", "null", '""'])
def test_blank_compiler_resolves_to_gcc(tmp_path, value):
    config = tmp_path / "build.yaml"
    config.write_text(
        f"project: {{name: demo}}\ntoolchain:\n  compiler: {value}\n", encoding="utf-8"
    )
    resolved = resolve_toolchain(load_config(config).toolchain)
    assert (resolved.cc, resolved.cxx, resolved.ar) == ("gcc", "g++", "ar")


def test_blank_compiler_keeps_the_prefix(tmp_path):
    config = tmp_path / "build.yaml"
    config.write_text(
        "project: {name: demo}\ntoolchain:\n  compiler:\n  prefix: arm-none-eabi-\n",
        encoding="utf-8",
    )
    resolved = resolve_toolchain(load_config(config).toolchain)
    assert resolved.cc == "arm-none-eabi-gcc"
    assert resolved.cxx == "arm-none-eabi-g++"
