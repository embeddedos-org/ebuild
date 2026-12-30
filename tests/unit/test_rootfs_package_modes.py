# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Packages installed into the rootfs keep the modes they were built with."""

import os
import shutil
import stat
from pathlib import Path

import pytest

from ebuild.system import rootfs
from ebuild.system.rootfs import RootfsBuilder


@pytest.mark.skipif(os.name == "nt", reason="Windows has no POSIX exec bit")
@pytest.mark.parametrize("mode", [0o755, 0o644, 0o444])
def test_install_packages_preserves_file_modes(tmp_path: Path, mode: int) -> None:
    prog = tmp_path / "pkg" / "opt" / "tool"
    prog.parent.mkdir(parents=True)
    prog.write_bytes(b"#!/bin/sh\n")
    prog.chmod(mode)

    builder = RootfsBuilder(tmp_path / "build")
    builder.create_skeleton()
    builder.install_packages([tmp_path / "pkg"])

    # A second install must work even when the first left a read-only file.
    builder.install_packages([tmp_path / "pkg"])

    installed = builder.rootfs_dir / "opt" / "tool"
    assert installed.read_bytes() == b"#!/bin/sh\n"
    assert stat.S_IMODE(installed.stat().st_mode) == mode


class _WindowsOs:
    """``os`` as on Windows: a read-only file can be neither replaced nor removed."""

    name = "nt"

    def __getattr__(self, attribute: str) -> object:
        return getattr(os, attribute)

    @staticmethod
    def _check_writable(path: str) -> None:
        if os.path.exists(path) and not os.stat(path).st_mode & stat.S_IWUSR:
            raise PermissionError(path)

    def replace(self, source: str, dest: str) -> None:
        self._check_writable(dest)
        os.replace(source, dest)

    def unlink(self, path: str) -> None:
        self._check_writable(path)
        os.unlink(path)


def test_install_packages_twice_on_windows_with_a_read_only_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    prog = tmp_path / "pkg" / "opt" / "tool"
    prog.parent.mkdir(parents=True)
    prog.write_bytes(b"x")
    prog.chmod(0o444)
    builder = RootfsBuilder(tmp_path / "build")
    builder.create_skeleton()
    monkeypatch.setattr(rootfs, "os", _WindowsOs())
    builder.install_packages([tmp_path / "pkg"])
    builder.install_packages([tmp_path / "pkg"])
    assert [p.name for p in (builder.rootfs_dir / "opt").iterdir()] == ["tool"]


def test_install_packages_refuses_to_put_a_file_inside_a_directory(tmp_path: Path) -> None:
    """A package file whose target is a directory is a conflict, not a file to
    drop inside it as opt/tool/tool."""
    (tmp_path / "pkg" / "opt").mkdir(parents=True)
    (tmp_path / "pkg" / "opt" / "tool").write_bytes(b"x")

    builder = RootfsBuilder(tmp_path / "build")
    builder.create_skeleton()
    target = builder.rootfs_dir / "opt" / "tool"
    target.mkdir()
    with pytest.raises(OSError):
        builder.install_packages([tmp_path / "pkg"])
    assert list(target.iterdir()) == []
    assert [p.name for p in target.parent.iterdir()] == ["tool"]


@pytest.mark.parametrize(
    "step",
    [
        "copyfile",
        pytest.param(
            "copymode",
            marks=pytest.mark.skipif(os.name == "nt", reason="Windows copies no mode"),
        ),
    ],
)
def test_install_packages_keeps_the_installed_file_when_the_copy_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, step: str
) -> None:
    """The old file goes only once the new one is ready."""
    prog = tmp_path / "pkg" / "opt" / "tool"
    prog.parent.mkdir(parents=True)
    prog.write_bytes(b"old")
    builder = RootfsBuilder(tmp_path / "build")
    builder.create_skeleton()
    builder.install_packages([tmp_path / "pkg"])
    prog.write_bytes(b"new")

    def fail(*_args: object, **_kwargs: object) -> None:
        raise PermissionError("unreadable")

    monkeypatch.setattr(shutil, step, fail)
    with pytest.raises(PermissionError):
        builder.install_packages([tmp_path / "pkg"])
    installed = builder.rootfs_dir / "opt" / "tool"
    assert installed.read_bytes() == b"old"
    assert [p.name for p in installed.parent.iterdir()] == ["tool"]


@pytest.mark.skipif(os.name == "nt", reason="Windows needs a privilege to create symlinks")
def test_install_packages_replaces_a_symlink_not_its_target(tmp_path: Path) -> None:
    (tmp_path / "pkg" / "opt").mkdir(parents=True)
    (tmp_path / "pkg" / "opt" / "tool").write_bytes(b"new")
    outside = tmp_path / "outside"
    outside.write_bytes(b"untouched")
    builder = RootfsBuilder(tmp_path / "build")
    builder.create_skeleton()
    installed = builder.rootfs_dir / "opt" / "tool"
    installed.parent.mkdir(exist_ok=True)
    installed.symlink_to(outside)
    builder.install_packages([tmp_path / "pkg"])
    assert not installed.is_symlink()
    assert installed.read_bytes() == b"new"
    assert outside.read_bytes() == b"untouched"
