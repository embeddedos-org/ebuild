# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A zip archive's execute bits survive extraction.

``zipfile.extractall`` ignores the Unix mode a zip records, so a
``configure`` script from a GitHub ``archive/<tag>.zip`` came out without
its execute bit and the autoconf build failed with "Permission denied".
"""

import os
import stat
import sys
import zipfile
from pathlib import Path

import pytest

from ebuild.packages.fetcher import PackageFetcher


def _zip_member(zf, name, mode, data=b"#!/bin/sh\nexit 0\n"):
    info = zipfile.ZipInfo(name)
    info.create_system = 3  # Unix: external_attr's high word is st_mode
    info.external_attr = mode << 16
    zf.writestr(info, data)


def _make_zip(path: Path) -> None:
    with zipfile.ZipFile(path, "w") as zf:
        _zip_member(zf, "pkg-1.0/configure", stat.S_IFREG | 0o755)
        _zip_member(zf, "pkg-1.0/README", stat.S_IFREG | 0o644, b"text\n")
        _zip_member(zf, "pkg-1.0/link", stat.S_IFLNK | 0o777, b"configure")


def test_execute_bits_are_restored_and_nothing_else(tmp_path, monkeypatch):
    archive = tmp_path / "pkg-1.0.zip"
    _make_zip(archive)

    chmods = []
    real_chmod = os.chmod

    def _recording_chmod(path, mode, *args, **kwargs):
        chmods.append((Path(path).name, mode))
        return real_chmod(path, mode, *args, **kwargs)

    monkeypatch.setattr("ebuild.packages.fetcher.os.chmod", _recording_chmod)

    out = tmp_path / "src"
    PackageFetcher(tmp_path / "dl")._extract(archive, out)

    assert (out / "pkg-1.0" / "README").read_text() == "text\n"
    # configure gains its execute bits; README has none to restore, and a
    # symlink entry (extracted by zipfile as a plain file) is left alone.
    assert [name for name, _ in chmods] == ["configure"]
    assert chmods[0][1] & 0o111 == 0o111
    assert not chmods[0][1] & (stat.S_ISUID | stat.S_ISGID)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX execute bits")
def test_configure_is_executable_after_extraction(tmp_path):
    archive = tmp_path / "pkg-1.0.zip"
    _make_zip(archive)

    out = tmp_path / "src"
    PackageFetcher(tmp_path / "dl")._extract(archive, out)

    assert os.access(out / "pkg-1.0" / "configure", os.X_OK)
    assert not os.access(out / "pkg-1.0" / "README", os.X_OK)
