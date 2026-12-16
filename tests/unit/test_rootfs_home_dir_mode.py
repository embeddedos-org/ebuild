# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Directories added to the rootfs must not depend on the build host's umask.

The FHS skeleton sets 0755 explicitly, but user homes and etc/systemd were
created with a bare ``mkdir``. Under umask 077 they came out 0700, and as the
image makes every entry root-owned, a user could not enter their own home.

Windows has no POSIX mode to read back, so the request for a mode is what is
recorded there; the umask test covers the real result on POSIX.
"""

import os
import stat

import pytest

from ebuild.system import rootfs
from ebuild.system.rootfs import RootfsBuilder

USERS = [{"name": "alice"}, {"name": "svc", "home": "/srv/app/data"}]
CREATED = ["home/alice", "srv", "srv/app", "srv/app/data", "etc/systemd"]


def test_created_directories_are_given_the_target_mode(tmp_path, monkeypatch):
    modes = {}
    monkeypatch.setattr(
        rootfs, "set_target_mode", lambda path, mode: modes.__setitem__(path, mode))

    root = RootfsBuilder(tmp_path).assemble(init_system="systemd", users=USERS)

    for name in CREATED:
        assert (root / name).is_dir()
        assert modes.get(root / name) == 0o755, name


@pytest.mark.skipif(os.name == "nt", reason="Windows has no umask to inherit")
def test_a_strict_umask_does_not_close_the_home_directory(tmp_path):
    previous = os.umask(0o077)
    try:
        root = RootfsBuilder(tmp_path).assemble(init_system="systemd", users=USERS)
    finally:
        os.umask(previous)

    for name in CREATED:
        assert stat.S_IMODE((root / name).stat().st_mode) == 0o755, name


def test_an_existing_directory_keeps_its_mode(tmp_path, monkeypatch):
    builder = RootfsBuilder(tmp_path)
    builder.create_skeleton()
    modes = {}
    monkeypatch.setattr(
        rootfs, "set_target_mode", lambda path, mode: modes.__setitem__(path, mode))

    builder.configure_users([{"name": "op", "home": "/root"}])

    assert builder.rootfs_dir / "root" not in modes
