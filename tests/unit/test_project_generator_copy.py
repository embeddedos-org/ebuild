# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Characterize which files copy mode takes from the eos and eboot checkouts."""

from pathlib import Path
from typing import Set

import pytest

from ebuild.eos_ai.eos_project_generator import EosProjectGenerator, ProjectManifest

EOS_WANTED = {
    "kernel/src/task.c",
    "kernel/include/eos/task.h",
    "hal/src/hal_common.c",
    "products/robot.h",
    "toolchains/arm.yaml",
    "toolchains/src/toolchain.c",
    "toolchains/include/eos/toolchain.h",
    "toolchains/CMakeLists.txt",
    "examples/motor/main.c",
    "schemas/board.json",
}
EOS_UNWANTED = {
    "kernel_extra/a.c",
    "hal/src/hal_linux.c",
    "products/watch.h",
    "toolchains/riscv.yaml",
    "examples/other/main.c",
    "CMakeLists.txt",
}
EBOOT_WANTED = {"hal/hal.c", "core/main.c", "configs/a.cfg", "boards/stm32f4/board.c"}
EBOOT_UNWANTED = {"core/dram_init.c", "boards/nrf52/board.c", "tests/t.c"}


def _tree(root: Path, files: Set[str]) -> Path:
    for name in files:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(name)
    return root


def _files(root: Path) -> Set[str]:
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


@pytest.fixture
def generator(tmp_path: Path) -> EosProjectGenerator:
    return EosProjectGenerator(
        eos_repo=str(_tree(tmp_path / "eos", EOS_WANTED | EOS_UNWANTED)),
        eboot_repo=str(_tree(tmp_path / "eboot", EBOOT_WANTED | EBOOT_UNWANTED)),
    )


@pytest.fixture
def manifest() -> ProjectManifest:
    """Each list also names something the checkout does not have."""
    return ProjectManifest(
        eos_dirs=["kernel", "missing-dir"],
        eos_files=["hal/src/hal_common.c", "missing.c"],
        eos_product="robot",
        eos_toolchain="arm.yaml",
        eos_examples=["motor", "missing-example"],
        eos_extras=["schemas", "docs"],
        eboot_dirs=["hal", "boards/stm32f4", "missing-dir"],
        eboot_files=["core/main.c", "missing.c"],
        eboot_extras=["configs", "tools"],
    )


def test_eos_copy(generator, manifest, tmp_path: Path) -> None:
    generator._copy_eos(manifest, tmp_path / "out" / "eos")
    assert _files(tmp_path / "out" / "eos") == EOS_WANTED


def test_eboot_copy(generator, manifest, tmp_path: Path) -> None:
    generator._copy_eboot(manifest, tmp_path / "out" / "eboot")
    assert _files(tmp_path / "out" / "eboot") == EBOOT_WANTED


def test_missing_toolchain_file_still_copies_its_sources(generator, manifest, tmp_path: Path) -> None:
    manifest.eos_toolchain = "missing.yaml"
    generator._copy_eos(manifest, tmp_path / "out")
    assert _files(tmp_path / "out") == EOS_WANTED - {"toolchains/arm.yaml"}


def test_no_product_and_no_toolchain(generator, tmp_path: Path) -> None:
    generator._copy_eos(ProjectManifest(eos_dirs=["kernel"]), tmp_path / "out")
    assert _files(tmp_path / "out") == {"kernel/src/task.c", "kernel/include/eos/task.h"}


def test_existing_files_are_overwritten_and_others_kept(generator, manifest, tmp_path: Path) -> None:
    out = _tree(tmp_path / "out", {"mine.txt"})
    (out / "kernel" / "src").mkdir(parents=True)
    (out / "kernel" / "src" / "task.c").write_text("old")
    generator._copy_eos(manifest, out)
    assert (out / "kernel" / "src" / "task.c").read_text() == "kernel/src/task.c"
    assert (out / "mine.txt").is_file()


def test_empty_manifest_creates_the_directory(generator, tmp_path: Path) -> None:
    generator._copy_eboot(ProjectManifest(), tmp_path / "a" / "b")
    assert _files(tmp_path / "a" / "b") == set()
    assert (tmp_path / "a" / "b").is_dir()
