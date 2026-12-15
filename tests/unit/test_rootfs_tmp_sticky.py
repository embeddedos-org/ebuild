# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""/tmp and /var/tmp must be world-writable and sticky (1777) on the target.

create_skeleton gave every FHS directory 0755, tmp and var/tmp included. The
image keeps POSIX modes and makes every member root-owned, so the booted
target's /tmp was root:root 0755 and no non-root process could create a
temporary file.

``set_target_mode`` is a no-op on Windows (no POSIX modes to set), so the
mode the builder *requests* is recorded on every host; on POSIX the mode the
directory actually has is checked too.
"""

import os
import stat
from pathlib import Path

import pytest

from ebuild.system import rootfs
from ebuild.system.rootfs import RootfsBuilder

STICKY_DIRS = ("tmp", "var/tmp")


@pytest.fixture
def requested_modes(monkeypatch):
    """Record each mode create_skeleton asks for, then apply it as usual."""
    requested = {}
    real_set_target_mode = rootfs.set_target_mode

    def recording_set_target_mode(path, mode):
        requested[Path(path)] = mode
        real_set_target_mode(path, mode)

    monkeypatch.setattr(rootfs, "set_target_mode", recording_set_target_mode)
    return requested


def test_skeleton_requests_sticky_world_writable_tmp(tmp_path, requested_modes):
    root = RootfsBuilder(tmp_path).create_skeleton()

    for d in STICKY_DIRS:
        assert oct(requested_modes[root / d]) == oct(0o1777), d
    # Only the scratch directories are world-writable.
    assert oct(requested_modes[root / "etc"]) == oct(0o755)


@pytest.mark.skipif(os.name == "nt", reason="needs a host with POSIX modes")
def test_skeleton_tmp_has_sticky_world_writable_mode(tmp_path):
    root = RootfsBuilder(tmp_path).create_skeleton()

    for d in STICKY_DIRS:
        assert oct(stat.S_IMODE((root / d).stat().st_mode)) == oct(0o1777), d
    assert oct(stat.S_IMODE((root / "etc").stat().st_mode)) == oct(0o755)


def test_image_built_on_windows_ships_sticky_tmp(tmp_path: Path, monkeypatch) -> None:
    """Windows has no POSIX modes to copy, so the image synthesises them."""
    import tarfile

    from ebuild.system import image
    from ebuild.system.image import ImageBuilder

    monkeypatch.setattr(image, "IS_WINDOWS", True)
    root = RootfsBuilder(tmp_path).assemble()
    archive = ImageBuilder(tmp_path).create(root, image_format="tar", label="t")
    with tarfile.open(archive) as tar:
        modes = {m.name: m.mode for m in tar.getmembers()}

    for d in STICKY_DIRS:
        assert oct(modes["./" + d]) == oct(0o1777), d
    assert oct(modes["./etc"]) == oct(0o755)
