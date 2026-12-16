# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A deliverable must contain only what the current build produced.

The packager collects into ``<output>/eos-<target>-v<version>`` and zips that
directory. It was never emptied, so packaging the same version again shipped
libraries and sources that had been removed since the previous run.
"""

import zipfile
from pathlib import Path
from typing import Set

from ebuild.deliverable_packager import package_deliverable

NAME = "eos-x86_64-v1.0.0"


def _package(tmp_path: Path) -> Set[str]:
    zpath = package_deliverable("x86_64", "1.0.0", str(tmp_path / "build"),
                                str(tmp_path / "dist"), str(tmp_path / "ws"))
    with zipfile.ZipFile(zpath) as zf:
        return {name[len(NAME) + 1:] for name in zf.namelist()}


def _write(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x")
    return path


def test_removed_files_are_not_shipped_again(tmp_path: Path) -> None:
    _write(tmp_path / "build" / "eos" / "build" / "libcurrent.a")
    _write(tmp_path / "ws" / "eos" / "core" / "current.c")
    removed = [
        _write(tmp_path / "build" / "eos" / "build" / "libold.a"),
        _write(tmp_path / "ws" / "eos" / "core" / "old.c"),
        _write(tmp_path / "build" / "eos-sdk-x86_64" / "old.cmake"),
        _write(tmp_path / "build" / "eosuite" / "old.h"),
        _write(tmp_path / "build" / "eos-image-x86_64.cpio.gz"),
    ]
    gone = {"libs/eos/libold.a", "source/eos/core/old.c", "sdk/old.cmake",
            "eosuite/include/old.h", "image/eos-image-x86_64.cpio.gz"}
    assert gone <= _package(tmp_path)

    for path in removed:
        path.unlink()
    second = _package(tmp_path)

    assert not gone & second
    assert {"libs/eos/libcurrent.a", "source/eos/core/current.c", "manifest.json"} <= second


def test_other_deliverables_are_left_alone(tmp_path: Path) -> None:
    (tmp_path / "ws").mkdir()
    other_version = _write(tmp_path / "dist" / "eos-x86_64-v0.9.0" / "libs" / "eos" / "a.a")
    beside = _write(tmp_path / "dist" / "notes.txt")
    _package(tmp_path)
    assert other_version.is_file()
    assert beside.is_file()
