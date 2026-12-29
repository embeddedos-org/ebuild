# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Packages installed into the rootfs keep the modes they were built with."""

import os
import stat

import pytest

from ebuild.system.rootfs import RootfsBuilder


@pytest.mark.skipif(os.name == "nt", reason="Windows has no POSIX exec bit")
@pytest.mark.parametrize("mode", [0o755, 0o644, 0o444])
def test_install_packages_preserves_file_modes(tmp_path, mode):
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


def test_install_packages_refuses_to_put_a_file_inside_a_directory(tmp_path):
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
