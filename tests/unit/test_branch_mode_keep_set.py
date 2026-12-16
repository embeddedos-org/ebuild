# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Branch mode must keep every file that copy mode copies.

Copy mode takes the toolchain file, examples, schemas, docs, configs, tools and
scripts the manifest lists. Branch mode deleted all of them from the branch.
"""

import shutil
import subprocess
from pathlib import Path
from typing import Set

import pytest

from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer
from ebuild.eos_ai.eos_project_generator import EosProjectGenerator

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=str(repo), check=True, capture_output=True)


def _repo(path: Path, files: Set[str]) -> Path:
    for name in files:
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        (path / name).write_text(name)
    _git(path, "init", "-q")
    _git(path, "config", "user.name", "t")
    _git(path, "config", "user.email", "t@example.invalid")
    _git(path, "add", "-A")
    _git(path, "commit", "-q", "-m", "init")
    return path


def _files(root: Path) -> Set[str]:
    names = (p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())
    return {name for name in names if not name.startswith(".git/")}


def test_branch_mode_keeps_what_copy_mode_copies(tmp_path: Path) -> None:
    profile = EosHardwareAnalyzer().interpret_text("STM32F407 motor controller with PWM")
    manifest = EosProjectGenerator().resolve_manifest(profile)
    assert manifest.eos_toolchain and manifest.eos_examples
    assert manifest.eos_extras and manifest.eboot_extras

    root_files = {"CMakeLists.txt", "README.md"}
    eos_files = root_files | {
        "toolchains/" + manifest.eos_toolchain,
        "toolchains/src/toolchain.c",
        "toolchains/include/eos/toolchain.h",
        "toolchains/CMakeLists.txt",
    }
    eos_files |= {f"examples/{name}/main.c" for name in manifest.eos_examples}
    eos_files |= {f"{name}/a.txt" for name in manifest.eos_extras}
    eboot_files = root_files | {f"{name}/a.txt" for name in manifest.eboot_extras}
    unwanted = {"toolchains/unused.yaml", "examples/unused/main.c", "unused/a.c"}

    eos = _repo(tmp_path / "eos", eos_files | unwanted)
    eboot = _repo(tmp_path / "eboot", eboot_files | {"unused/a.c"})
    generator = EosProjectGenerator(eos_repo=str(eos), eboot_repo=str(eboot))

    copied = tmp_path / "copied"
    generator._copy_eos(manifest, copied / "eos")
    generator._copy_eboot(manifest, copied / "eboot")
    generator.generate(profile, str(tmp_path / "out"), mode="branch", branch="customer/test")

    assert _files(copied / "eos") <= _files(eos) == eos_files
    assert _files(copied / "eboot") <= _files(eboot) == eboot_files
