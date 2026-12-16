# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A hard-linked /etc/shadow must stay private in an image built on Windows.

tar stores a hard-linked file's bytes under the first name it meets and the
other names as links to it. Only ``etc/shadow`` was treated as private, so a
second name that sorts first (``etc/backup``) carried the password hashes as
0644, and the ``etc/shadow`` link itself kept the host's 0666, which Python's
tarfile applies to the shared file on extraction.

The synthesised-mode branch is selected by ``image.IS_WINDOWS``; patching it
exercises that branch on every host.
"""

import os
import tarfile

import pytest

from ebuild.system import image
from ebuild.system.image import ImageBuilder
from ebuild.system.rootfs import RootfsBuilder


def _tar_modes(build_dir, rootfs):
    archive = ImageBuilder(build_dir).create(rootfs, image_format="tar", label="t")
    with tarfile.open(archive) as tar:
        return {m.name: oct(m.mode) for m in tar.getmembers()}


@pytest.fixture
def rootfs(tmp_path, monkeypatch):
    monkeypatch.setattr(image, "IS_WINDOWS", True)
    return RootfsBuilder(tmp_path).assemble(root_password_hash="$6$salt$hash")


@pytest.mark.parametrize("other", ["etc/backup", "var/zz-shadow"])
def test_every_name_of_a_hard_linked_shadow_is_private(tmp_path, rootfs, other):
    """One name sorts before etc/shadow in the archive and one after."""
    os.link(rootfs / "etc" / "shadow", rootfs / other)

    modes = _tar_modes(tmp_path, rootfs)

    assert modes["./etc/shadow"] == oct(0o600)
    assert modes[f"./{other}"] == oct(0o600)
    assert modes["./etc/passwd"] == oct(0o644)


def test_a_hard_link_to_a_public_file_is_not_world_writable(tmp_path, rootfs):
    os.link(rootfs / "etc" / "passwd", rootfs / "etc" / "passwd-copy")

    modes = _tar_modes(tmp_path, rootfs)

    assert modes["./etc/passwd"] == oct(0o644)
    assert modes["./etc/passwd-copy"] == oct(0o644)
