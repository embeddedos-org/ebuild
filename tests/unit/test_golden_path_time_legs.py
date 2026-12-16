# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""What tools/golden-path-time.py runs, where, and what it records."""

import importlib.util
import json
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[2] / "tools" / "golden-path-time.py"

NAMES = [
    "ebuild --version",
    "ebuild init (rtos/stm32f4)",
    "ebuild build (examples/hello_world)",
    "ebuild platforms list",
    "ebuild sim (scaffolded project)",
]


@pytest.fixture
def tool():
    spec = importlib.util.spec_from_file_location("golden_path_time", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _measure(tool, monkeypatch, tmp_path, *, checkout, scaffold, failing=()):
    """Run main() with a recorded run(); return (commands, legs)."""
    root = tmp_path / "checkout"
    (root / "ebuild" / "cli").mkdir(parents=True)
    if checkout:
        (root / "ebuild" / "cli" / "golden_path.py").write_text("")
    commands = []

    def fake_run(cmd, cwd):
        commands.append((cmd, Path(cwd).name))
        if scaffold and cmd[1] == "init":
            (Path(cwd) / cmd[2]).mkdir()
        return (1 if cmd[1] in failing else 0), 1.23456, f"ran {cmd[1]}"

    log = tmp_path / "log.json"
    monkeypatch.setattr(tool, "run", fake_run)
    monkeypatch.setattr(tool.sys, "argv", [
        "golden-path-time.py", "--ebuild-checkout", str(root), "--log", str(log)])
    assert tool.main() == 0
    return commands, json.loads(log.read_text(encoding="utf-8"))


def test_every_leg_runs_in_order(tool, monkeypatch, tmp_path):
    commands, log = _measure(
        tool, monkeypatch, tmp_path, checkout=True, scaffold=True, failing=("sim",))

    assert [cmd for cmd, _ in commands] == [
        ["ebuild", "--version"],
        ["ebuild", "init", "gp-blink", "--template", "rtos", "--target", "stm32f4"],
        ["ebuild", "build"],
        ["ebuild", "platforms", "list"],
        ["ebuild", "sim", "--timeout", "5"],
    ]
    assert commands[2][1] == "hello_world"
    assert commands[4][1] == "gp-blink"
    assert log == {
        "legs": [
            {"leg": name, "status": status, "seconds": 1.235, "detail": f"ran {arg}"}
            for name, status, arg in zip(
                NAMES, ["OK"] * 4 + ["BLOCKED"],
                ["--version", "init", "build", "platforms", "sim"])
        ],
        "total_seconds": 6.175,
    }


def test_legs_without_their_input_are_blocked_and_not_run(tool, monkeypatch, tmp_path):
    commands, log = _measure(
        tool, monkeypatch, tmp_path, checkout=False, scaffold=False)

    assert [cmd[1] for cmd, _ in commands] == ["--version", "init", "platforms"]
    assert [leg["leg"] for leg in log["legs"]] == NAMES
    assert log["legs"][2] == {
        "leg": NAMES[2], "status": "BLOCKED", "seconds": 0.0,
        "detail": "no ebuild checkout given (pass --ebuild-checkout PATH)"}
    assert log["legs"][4] == {
        "leg": NAMES[4], "status": "BLOCKED", "seconds": 0.0,
        "detail": "leg 2 did not produce a project dir"}
