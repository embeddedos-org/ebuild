# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A tar image that fails part-way must not be left behind.

`_create_tar` opened the output and added the rootfs inside a ``with``
block. When a member could not be archived (a file the builder cannot read,
a rootfs that vanished), tarfile closed the gzip stream on the way out, so
``<label>.tar.gz`` stayed on disk holding only the members written before
the error. That file lists and extracts cleanly as a smaller rootfs, under
the name of the real image.
"""

from __future__ import annotations

import tarfile
from pathlib import Path

import pytest

from ebuild.system.image import ImageBuilder


def _rootfs(tmp_path: Path) -> Path:
    rootfs = tmp_path / "rootfs"
    (rootfs / "etc").mkdir(parents=True)
    (rootfs / "etc" / "hostname").write_text("eos\n", encoding="utf-8")
    (rootfs / "etc" / "secret").write_text("x\n", encoding="utf-8")
    return rootfs


def test_unreadable_member_leaves_no_partial_image(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rootfs = _rootfs(tmp_path)
    real_addfile = tarfile.TarFile.addfile

    def addfile(self, tarinfo, fileobj=None):
        if tarinfo.name.endswith("etc/secret"):
            raise PermissionError(13, "Permission denied", "etc/secret")
        return real_addfile(self, tarinfo, fileobj)

    monkeypatch.setattr(tarfile.TarFile, "addfile", addfile)

    builder = ImageBuilder(tmp_path / "build")
    with pytest.raises(PermissionError):
        builder.create(rootfs, image_format="tar", label="eos-rootfs")

    assert not (tmp_path / "build" / "images" / "eos-rootfs.tar.gz").exists()


def test_missing_rootfs_leaves_no_image(tmp_path: Path) -> None:
    builder = ImageBuilder(tmp_path / "build")
    with pytest.raises(OSError):
        builder.create(tmp_path / "missing", image_format="tar", label="eos-rootfs")

    assert not (tmp_path / "build" / "images" / "eos-rootfs.tar.gz").exists()


def test_successful_tar_image_is_kept(tmp_path: Path) -> None:
    builder = ImageBuilder(tmp_path / "build")
    output = builder.create(_rootfs(tmp_path), image_format="tar", label="eos-rootfs")

    with tarfile.open(output) as tar:
        names = tar.getnames()
    assert "./etc/hostname" in names
    assert "./etc/secret" in names
