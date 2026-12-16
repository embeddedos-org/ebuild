# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""`ebuild doctor` must look for ninja where the build looks for it.

ninja_command() uses a ninja on PATH and otherwise runs the ``ninja`` wheel,
which is a dependency of ebuild. The doctor only looked on PATH, so a working
installation whose virtualenv was not activated was told that ninja "will
stop a build", and the command exited 1.
"""

from ebuild.system import doctor as doc


def _ninja(monkeypatch, on_path, wheel):
    monkeypatch.setattr(
        doc.shutil, "which",
        lambda name: f"/usr/bin/{name}" if name != "ninja" or on_path else None)
    monkeypatch.setattr(
        "importlib.util.find_spec", lambda _name: object() if wheel else None)
    commands = []
    monkeypatch.setattr(
        doc, "_version_of", lambda *argv: commands.append(argv) or "1.12.1")
    checks = doc.host_checks()
    (check,) = [c for c in checks if c.name == "ninja"]
    return check, checks, commands


def test_the_wheel_is_enough(monkeypatch):
    check, checks, commands = _ninja(monkeypatch, on_path=False, wheel=True)

    assert check.status == doc.OK
    assert "1.12.1" in check.detail
    assert (doc.sys.executable, "-m", "ninja", "--version") in commands
    assert doc.exit_code(checks) == 0


def test_a_ninja_on_path_is_reported_first(monkeypatch):
    check, _, _ = _ninja(monkeypatch, on_path=True, wheel=True)

    assert check.status == doc.OK
    assert "/usr/bin/ninja" in check.detail


def test_neither_is_still_a_problem(monkeypatch):
    check, checks, _ = _ninja(monkeypatch, on_path=False, wheel=False)

    assert check.status == doc.MISSING
    assert "pip install ninja" in check.fix
    assert doc.exit_code(checks) == 1
