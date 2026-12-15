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

import tarfile
from pathlib import Path

from ebuild.system import image
from ebuild.system.image import ImageBuilder
from ebuild.system.rootfs import RootfsBuilder


def _tar_modes(build_dir: Path) -> dict:
    rootfs = RootfsBuilder(build_dir).assemble(
        users=[{"name": "alice", "password_hash": "$6$salt$hash"}],
        root_password_hash="$6$salt$roothash",
    )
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
