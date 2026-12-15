# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""`package` and `test` must find the build directory `build` wrote.

`build` and `configure` anchor a relative --build-dir to the project
(``_resolve_build_dir``; see tests/ebuild/test_build_dir_resolution.py).
`package` and `test` still used it relative to the process cwd, so with
``--config`` naming a project elsewhere:

  * `package` looked beside the cwd: "No built artifact at _build\\app.exe"
    right after a successful `ebuild build --config myproj/build.yaml`.
  * `test` wrote build.ninja into ``<cwd>/_build`` and ran ninja from the cwd,
    while the source paths inside build.ninja are relative to the project.
"""

from __future__ import annotations

import subprocess
import textwrap
from pathlib import Path
from types import SimpleNamespace

import pytest
from click.testing import CliRunner

from ebuild.build.layout import executable_output_path
from ebuild.cli import commands


pytestmark = pytest.mark.needs_yaml


@pytest.fixture
def outside_project(tmp_path, monkeypatch):
    """A project in ``<tmp>/myproj`` with the cwd left at ``<tmp>``."""
    project_dir = tmp_path / "myproj"
    (project_dir / "src").mkdir(parents=True)
    (project_dir / "tests").mkdir()
    (project_dir / "src" / "main.c").write_text(
        "int main(void) { return 0; }\n", encoding="utf-8")
    (project_dir / "tests" / "t.c").write_text(
        "int main(void) { return 0; }\n", encoding="utf-8")
    (project_dir / "build.yaml").write_text(textwrap.dedent("""\
        project:
          name: demo
          version: "1.0.0"

        targets:
          - name: app
            type: executable
            sources: ["src/main.c"]
          - name: unit
            type: test
            sources: ["tests/t.c"]
        """), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return SimpleNamespace(cwd=tmp_path, project_dir=project_dir)


def test_package_from_outside_finds_the_artifact_build_produced(
    outside_project, monkeypatch
):
    artifact = executable_output_path(
        outside_project.project_dir / "_build", "app")
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b"\x7fELF" + b"\x00" * 64)

    packed = []

    def fake_pack(tool, payload, output, **_kw):
        packed.append(Path(payload))
        Path(output).write_bytes(b"EFW")

    # efwtool is the boundary: its own tests cover the format.
    monkeypatch.setattr("ebuild.build.firmware_image.find_efwtool",
                        lambda _repos: Path("efwtool"))
    monkeypatch.setattr("ebuild.build.firmware_image.pack", fake_pack)
    monkeypatch.setattr("ebuild.build.firmware_image.verify",
                        lambda _tool, _image: "OK")

    result = CliRunner().invoke(
        commands.cli, ["package", "--config", "myproj/build.yaml"])

    assert "No built artifact" not in result.output
    assert result.exit_code == 0, result.output
    assert [p.resolve() for p in packed] == [artifact.resolve()]


def test_test_from_outside_builds_in_the_project_and_runs_ninja_there(
    outside_project, monkeypatch
):
    calls = []

    def fake_run(cmd, *args, **kwargs):
        cmd = [str(c) for c in cmd]
        cwd = kwargs.get("cwd")
        calls.append(SimpleNamespace(cmd=cmd, cwd=cwd))
        if "-f" in cmd:
            # Stand in for ninja: produce each requested output, resolved the
            # way ninja would resolve it -- against its own cwd.
            base = Path(cwd) if cwd else Path.cwd()
            for target in cmd[cmd.index("-f") + 2:]:
                out = Path(target) if Path(target).is_absolute() else base / target
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(b"")
        return subprocess.CompletedProcess(cmd, returncode=0,
                                           stdout=b"", stderr=b"")

    monkeypatch.setattr("ebuild.cli.commands.subprocess.run", fake_run)
    monkeypatch.setattr(commands, "_install_packages", lambda *a, **k: {})
    monkeypatch.setattr(commands, "_workspace_repo_paths", lambda: {})

    result = CliRunner().invoke(
        commands.cli, ["test", "--config", "myproj/build.yaml"])

    assert result.exit_code == 0, result.output
    assert (outside_project.project_dir / "_build" / "build.ninja").is_file()
    assert not (outside_project.cwd / "_build").exists(), (
        "test wrote its build tree beside the cwd instead of the project"
    )

    ninja = next(c for c in calls if "-f" in c.cmd)
    assert ninja.cwd is not None
    assert Path(ninja.cwd).resolve() == outside_project.project_dir.resolve()
    ninja_file = Path(ninja.cmd[ninja.cmd.index("-f") + 1])
    resolved = ninja_file if ninja_file.is_absolute() else Path(ninja.cwd) / ninja_file
    assert resolved.is_file()
    assert "All 1 test targets passed." in result.output
