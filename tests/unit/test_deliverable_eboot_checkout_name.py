# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A deliverable includes the eBoot source when the checkout is named eBoot.

``collect_source`` looked only for ``<workspace>/eboot``. The bootloader's
checkout is often named ``eBoot`` (``ebuild.deps.manager`` resolves both
spellings), and on a case-sensitive file system that workspace produced a
deliverable with no bootloader source and no warning.
"""

import os

from ebuild import deliverable_packager
from ebuild.sdk_generator import get_target_info

_real_isdir = os.path.isdir


def _case_sensitive_isdir(path):
    """os.path.isdir as Linux answers it, also on Windows and macOS."""
    if not _real_isdir(path):
        return False
    parent, name = os.path.split(os.path.normpath(path))
    return not name or name in os.listdir(parent or ".")


def test_eboot_checkout_named_eBoot_is_collected(tmp_path, monkeypatch):
    monkeypatch.setattr(os.path, "isdir", _case_sensitive_isdir)
    ws = tmp_path / "ws"
    core = ws / "eBoot" / "core"
    core.mkdir(parents=True)
    (core / "bootctl.c").write_text("int x;\n")
    (ws / "eBoot" / "CMakeLists.txt").write_text("project(eboot C)\n")
    out = tmp_path / "out"  # package_deliverable creates it first
    out.mkdir()

    deliverable_packager.collect_source(str(ws), str(out), "x86_64",
                                        get_target_info("x86_64"))

    assert (out / "eboot" / "core" / "bootctl.c").is_file()
    assert (out / "eboot" / "CMakeLists.txt").is_file()


def test_lowercase_eboot_checkout_is_still_collected(tmp_path, monkeypatch):
    monkeypatch.setattr(os.path, "isdir", _case_sensitive_isdir)
    ws = tmp_path / "ws"
    (ws / "eboot" / "core").mkdir(parents=True)
    (ws / "eboot" / "core" / "bootctl.c").write_text("int x;\n")
    out = tmp_path / "out"  # package_deliverable creates it first
    out.mkdir()

    deliverable_packager.collect_source(str(ws), str(out), "x86_64",
                                        get_target_info("x86_64"))

    assert (out / "eboot" / "core" / "bootctl.c").is_file()
