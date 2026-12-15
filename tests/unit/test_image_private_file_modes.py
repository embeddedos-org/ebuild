# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""/etc/shadow must stay private in an image built on Windows.

Windows has no POSIX mode for the archive writer to copy, so it synthesises
one from the target layout: 0755 under the exec directories, 0644 for every
other file. Nothing special-cased /etc/shadow, so a tar image built on
Windows shipped the password-hash file world-readable (0644).

The synthesised-mode branch is selected by ``image.IS_WINDOWS``; patching it
exercises that branch on every host, so the test is not Windows-only.
"""

from __future__ import annotations

import os
import tarfile
from pathlib import Path

import pytest

from ebuild.system import image
from ebuild.system.image import ImageBuilder
from ebuild.system.rootfs import RootfsBuilder


def _assemble(build_dir: Path) -> Path:
    return Path(
        RootfsBuilder(build_dir).assemble(
            users=[{"name": "alice", "password_hash": "$6$salt$hash"}],
            root_password_hash="$6$salt$roothash",
        )
    )


def _tar_modes(build_dir: Path, rootfs: Path | None = None) -> dict:
    if rootfs is None:
        rootfs = _assemble(build_dir)
    archive = ImageBuilder(build_dir).create(rootfs, image_format="tar", label="t")
    with tarfile.open(archive) as tar:
        return {m.name: m.mode for m in tar.getmembers()}


def test_shadow_is_private_when_modes_are_synthesised(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(image, "IS_WINDOWS", True)

    modes = _tar_modes(tmp_path)

    assert oct(modes["./etc/shadow"]) == oct(0o600)
    # Only the private file changes: the public account files stay readable.
    assert oct(modes["./etc/passwd"]) == oct(0o644)
    assert oct(modes["./etc/group"]) == oct(0o644)


@pytest.mark.skipif(
    os.name == "nt", reason="creating a symlink on Windows needs a privilege"
)
def test_shadow_symlink_target_is_private_when_modes_are_synthesised(
    tmp_path: Path, monkeypatch
) -> None:
    """A symlinked /etc/shadow puts the hashes in another member.

    tar does not apply a symlink's own mode on extraction, so giving the
    link 0600 protects nothing: the mode that decides who can read the
    hashes is the one on the file the link points at. Naming only the link
    left that file at the synthesised default of 0644.
    """
    monkeypatch.setattr(image, "IS_WINDOWS", True)
    rootfs = _assemble(tmp_path)
    hashes = rootfs / "etc" / "shadow"
    moved = rootfs / "var" / "shadow"
    moved.parent.mkdir(parents=True, exist_ok=True)
    moved.write_bytes(hashes.read_bytes())
    hashes.unlink()
    os.symlink("../var/shadow", hashes)

    modes = _tar_modes(tmp_path, rootfs)

    assert oct(modes["./var/shadow"]) == oct(0o600)
    # The public account files are still readable, and the link is untouched.
    assert oct(modes["./etc/passwd"]) == oct(0o644)


@pytest.mark.skipif(
    os.name == "nt", reason="creating a symlink on Windows needs a privilege"
)
def test_shadow_under_a_symlinked_parent_is_private(tmp_path: Path, monkeypatch) -> None:
    """A symlinked *parent* moves the hashes too.

    With ``etc -> config``, ``(rootfs / "etc/shadow").is_symlink()`` is false
    -- only the parent is a link -- while the member carrying the hashes is
    ``./config/shadow``. Resolving only paths that are themselves symlinks
    left that member at the synthesised default of 0644.
    """
    monkeypatch.setattr(image, "IS_WINDOWS", True)
    rootfs = _assemble(tmp_path)
    etc = rootfs / "etc"
    config = rootfs / "config"
    etc.rename(config)
    os.symlink("config", etc)

    modes = _tar_modes(tmp_path, rootfs)

    assert oct(modes["./config/shadow"]) == oct(0o600)
    # Only the hash files move: the public account files stay readable.
    assert oct(modes["./config/passwd"]) == oct(0o644)
