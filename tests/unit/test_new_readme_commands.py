"""The README that `ebuild new` writes must only give build commands that can
work in the project it was written into."""
import os
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import List, Tuple

import pytest
from click.testing import CliRunner

from ebuild.cli.commands import cli

REPO = Path(__file__).resolve().parents[2]
EOS = REPO / "core" / "eos"

TEMPLATES = ["bare-metal", "ble-sensor", "rtos-app", "linux-app",
             "secure-boot", "safety-critical"]
HOST_COMPILERS = ("gcc", "cc", "clang")


def scaffold(tmp_path: Path, template: str) -> Path:
    """Run `ebuild new proj` in <tmp>/projects and return the project folder."""
    parent = tmp_path / "projects"
    parent.mkdir()
    result = CliRunner().invoke(
        cli, ["new", "proj", "--template", template,
              "--output-dir", str(parent)])
    assert result.exit_code == 0, result.output
    return parent / "proj"


def readme_commands(project: Path) -> List[Tuple[Path, str]]:
    """Each command of the README's ```bash blocks, with the folder it runs in.

    A reader starts in the project folder; a `cd` line moves them for the
    commands that follow it. A line ending in a backslash continues on the next.
    """
    commands: List[Tuple[Path, str]] = []
    cwd = project
    in_block = False
    pending = ""
    for raw in (project / "README.md").read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("```"):
            in_block = line == "```bash" and not in_block
            continue
        if not in_block or not line or line.startswith("#"):
            continue
        if line.endswith("\\"):
            pending += line[:-1]
            continue
        line, pending = pending + line, ""
        if line.startswith("cd "):
            cwd = Path(os.path.normpath(cwd / line[3:].strip()))
            continue
        commands.append((cwd, line))
    return commands


@pytest.mark.parametrize("template", TEMPLATES)
def test_readme_has_a_build_command(tmp_path: Path, template: str) -> None:
    project = scaffold(tmp_path, template)
    assert (project, "ebuild build") in readme_commands(project)


@pytest.mark.parametrize("template", TEMPLATES)
def test_readme_cmake_command_has_a_cmakelists(tmp_path: Path, template: str) -> None:
    project = scaffold(tmp_path, template)
    for cwd, line in readme_commands(project):
        if cwd == project and shlex.split(line)[:2] == ["cmake", "-B"]:
            assert (project / "CMakeLists.txt").is_file(), (
                f"{template}: README says to run `{line}` in the project,\n"
                f"which has no CMakeLists.txt: {sorted(p.name for p in project.iterdir())}")


@pytest.mark.parametrize("template", TEMPLATES)
def test_readme_host_compile_command_builds(tmp_path: Path, template: str) -> None:
    project = scaffold(tmp_path, template)
    compiles = [shlex.split(line) for cwd, line in readme_commands(project)
                if cwd == project and shlex.split(line)[0] in HOST_COMPILERS]
    if not compiles:
        return
    compiler = next((shutil.which(c) for c in HOST_COMPILERS if shutil.which(c)), None)
    if compiler is None or not EOS.is_dir():
        pytest.skip("needs a host C compiler and core/eos")
    # The commands look for the EoS headers two levels above the project.
    for part in ("hal", "kernel"):
        shutil.copytree(EOS / part / "include", tmp_path / "eos" / part / "include")
    for argv in compiles:
        done = subprocess.run([compiler] + argv[1:], cwd=project, check=False,
                              capture_output=True, text=True)
        assert done.returncode == 0, (
            f"{template}: README command `{' '.join(argv)}` fails:\n{done.stderr}")
