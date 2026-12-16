# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""--config, --build-dir and --backend are the same option on every command."""

import click
import pytest

from ebuild.cli.commands import cli

EXPECTED = {
    "config_path": (["--config"], "build.yaml", "Path to the build configuration file."),
    "build_dir": (["--build-dir"], "_build", "Build output directory."),
    "backend": (["--backend"], None, "Force a specific build backend."),
}

COMMANDS = {
    "build": ["config_path", "build_dir", "backend"],
    "configure": ["config_path", "build_dir", "backend"],
    "info": ["config_path"],
    "install": ["config_path", "build_dir"],
    "add": ["config_path"],
    "system": ["config_path", "build_dir"],
    "firmware": ["config_path", "build_dir"],
    "list-packages": ["config_path"],
    "search": ["config_path"],
    "test": ["config_path", "build_dir"],
    "package": ["config_path", "build_dir"],
    "pipeline": ["build_dir"],
}


@pytest.mark.parametrize(
    "command, parameter",
    [(command, name) for command, names in COMMANDS.items() for name in names],
)
def test_option_definition(command, parameter):
    (option,) = [p for p in cli.commands[command].params if p.name == parameter]
    opts, default, help_text = EXPECTED[parameter]

    assert option.opts == opts
    assert option.default == default
    assert option.help == help_text
    assert not option.required
    if parameter == "backend":
        assert list(option.type.choices) == [
            "auto", "cmake", "make", "meson", "cargo", "ninja", "kbuild"]
    else:
        # A missing file is reported by the command, not rejected by click.
        assert isinstance(option.type, click.Path) and not option.type.exists


@pytest.mark.parametrize("command", sorted(COMMANDS))
def test_options_keep_their_order_in_help(command):
    names = [p.name for p in cli.commands[command].params if p.name in EXPECTED]
    assert names == COMMANDS[command]
