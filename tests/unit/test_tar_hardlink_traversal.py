# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Hard-link targets in a tar are relative to the archive root.

On interpreters without ``tarfile.data_filter`` (Python < 3.12 without the
backport), ``PackageFetcher`` checks each link member itself before
``extractall``. It resolved every link target against the member's own
directory, which is right for a symlink but wrong for a hard link: tarfile
resolves a hard link's ``linkname`` from the archive root. So member
``a/b/h`` -> ``../victim.txt`` passed the check (``extract/a/b/../victim.txt``
is inside) while tarfile linked ``extract/../victim.txt``, and a later regular
``a/b/h`` member then overwrote that file outside the extraction directory.
"""

from __future__ import annotations

import hashlib
import io
import tarfile

import pytest

from ebuild.packages.fetcher import FetchError, PackageFetcher
from ebuild.packages.recipe import PackageRecipe

URL = "https://example.com/pkg-1.0.tar.gz"


def _tar_bytes(members):
    """A .tar.gz built from (TarInfo, data-or-None) pairs, with fixed mtimes."""
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        for info, data in members:
            info.mtime = 0
            if data is None:
                tar.addfile(info)
            else:
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
    return out.getvalue()


def _file(name, data):
    return tarfile.TarInfo(name), data


def _hardlink(name, target):
    info = tarfile.TarInfo(name)
    info.type = tarfile.LNKTYPE
    info.linkname = target
    return info, None


@pytest.fixture
def no_data_filter(monkeypatch):
    """Take the pre-3.12 extraction path regardless of the running Python."""
    monkeypatch.delattr(tarfile, "data_filter", raising=False)


def _fetch(tmp_path, monkeypatch, archive):
    class _FakeResponse(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *exc_info):
            return False

    monkeypatch.setattr(
        "ebuild.packages.fetcher.urllib.request.urlopen",
        lambda request, timeout=None: _FakeResponse(archive),
    )
    recipe = PackageRecipe(
        name="pkg",
        version="1.0",
        url=URL,
        checksum="sha256:" + hashlib.sha256(archive).hexdigest(),
    )
    return PackageFetcher(tmp_path / "dl").fetch(recipe, tmp_path / "src")


def test_hardlink_escaping_the_archive_root_is_rejected(
    tmp_path, monkeypatch, no_data_filter
):
    victim = tmp_path / "victim.txt"
    victim.write_text("original", encoding="utf-8")
    archive = _tar_bytes([
        _hardlink("a/b/h", "../victim.txt"),
        _file("a/b/h", b"PWNED"),
    ])

    with pytest.raises(FetchError, match="Tar link path traversal detected"):
        _fetch(tmp_path, monkeypatch, archive)

    assert victim.read_text(encoding="utf-8") == "original"


def test_hardlink_inside_the_archive_still_extracts(
    tmp_path, monkeypatch, no_data_filter
):
    archive = _tar_bytes([
        _file("a/x", b"payload"),
        _hardlink("a/b/h", "a/x"),
    ])

    src = _fetch(tmp_path, monkeypatch, archive)

    assert (src / "a" / "b" / "h").read_bytes() == b"payload"


def test_symlink_relative_to_its_own_directory_still_extracts(
    tmp_path, monkeypatch, no_data_filter
):
    info = tarfile.TarInfo("a/b/s")
    info.type = tarfile.SYMTYPE
    info.linkname = "../x"
    archive = _tar_bytes([_file("a/x", b"payload"), (info, None)])

    try:
        src = _fetch(tmp_path, monkeypatch, archive)
    except FetchError as e:
        # Only a check rejection fails the test; a host that cannot create
        # symlinks (Windows without the privilege) is not what is tested.
        assert "traversal" not in str(e)
        pytest.skip(f"host cannot create symlinks: {e}")

    assert (src / "a" / "b" / "s").read_bytes() == b"payload"
