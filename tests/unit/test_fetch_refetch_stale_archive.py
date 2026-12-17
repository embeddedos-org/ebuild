# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A cached archive that no longer matches the recipe is downloaded again.

The download cache is keyed on the package slug and the URL's file name, so
a recipe that keeps its name, version and file name but changes its URL or
checksum -- moving to a mirror, or re-pinning a regenerated GitHub tag
archive -- maps to the archive fetched for the old recipe. fetch() used to
verify that stale copy, delete it and fail with a checksum mismatch, so the
first build after every such recipe update failed although the new URL
serves exactly the bytes the recipe pins.

No test here touches the network: ``urlopen`` serves a tarball whose
contents name the URL it was asked for.
"""

import gzip
import hashlib
import io
import tarfile

import pytest

from ebuild.packages.fetcher import FetchError, PackageFetcher
from ebuild.packages.recipe import PackageRecipe

OLD_URL = "https://github.com/example-org/demo/archive/refs/tags/v1.0.tar.gz"
NEW_URL = "https://mirror.example.org/demo/archive/refs/tags/v1.0.tar.gz"


def _targz(marker):
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tar:
        data = marker.encode("utf-8")
        info = tarfile.TarInfo("pkg/marker.txt")
        info.size = len(data)
        info.mtime = 0
        tar.addfile(info, io.BytesIO(data))
    out = io.BytesIO()
    with gzip.GzipFile(fileobj=out, mode="wb", mtime=0) as gz:
        gz.write(raw.getvalue())
    return out.getvalue()


def _recipe(url, checksum=None):
    if checksum is None:
        checksum = "sha256:" + hashlib.sha256(_targz(url)).hexdigest()
    return PackageRecipe(name="demo", version="1.0", url=url, checksum=checksum)


@pytest.fixture
def downloads(monkeypatch):
    calls = []

    class _Response(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *exc_info):
            return False

    def _urlopen(request, timeout=None):
        url = request.full_url if hasattr(request, "full_url") else request
        calls.append(url)
        return _Response(_targz(url))

    monkeypatch.setattr("ebuild.packages.fetcher.urllib.request.urlopen", _urlopen)
    return calls


def test_a_recipe_moved_to_another_url_downloads_it_instead_of_failing(tmp_path, downloads):
    fetcher = PackageFetcher(tmp_path / "dl")
    fetcher.fetch(_recipe(OLD_URL), tmp_path / "old")

    src = tmp_path / "new"
    fetcher.fetch(_recipe(NEW_URL), src)

    assert (src / "pkg" / "marker.txt").read_text(encoding="utf-8") == NEW_URL
    assert downloads == [OLD_URL, NEW_URL]


def test_a_fresh_download_that_mismatches_is_not_fetched_twice(tmp_path, downloads):
    """The retry is for a stale cached copy only: bytes just downloaded
    that do not match are a real mismatch and fail at once."""
    fetcher = PackageFetcher(tmp_path / "dl")

    with pytest.raises(FetchError, match="Checksum mismatch"):
        fetcher.fetch(_recipe(OLD_URL, checksum="sha256:" + "0" * 64), tmp_path / "src")

    assert downloads == [OLD_URL]
    assert fetcher.is_downloaded(_recipe(OLD_URL)) is False


def test_a_stale_copy_whose_new_download_also_mismatches_still_fails(tmp_path, downloads):
    fetcher = PackageFetcher(tmp_path / "dl")
    fetcher.fetch(_recipe(OLD_URL), tmp_path / "old")

    with pytest.raises(FetchError, match="Checksum mismatch"):
        fetcher.fetch(_recipe(NEW_URL, checksum="sha256:" + "0" * 64), tmp_path / "new")

    assert downloads == [OLD_URL, NEW_URL]


def test_offline_mode_does_not_download_to_replace_a_stale_copy(tmp_path, downloads, monkeypatch):
    fetcher = PackageFetcher(tmp_path / "dl")
    fetcher.fetch(_recipe(OLD_URL), tmp_path / "old")
    monkeypatch.setenv("EBUILD_OFFLINE", "1")

    with pytest.raises(FetchError, match="Checksum mismatch"):
        fetcher.fetch(_recipe(NEW_URL), tmp_path / "new")

    assert downloads == [OLD_URL]
