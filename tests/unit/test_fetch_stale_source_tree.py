# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Fetching a package again replaces its source tree.

The archive was extracted over whatever the last attempt left behind. A
source file dropped from the archive stayed and was still compiled by a build
that globs, and the objects of an in-source make survived a change of flags.
"""

import io
import tarfile

import pytest

from ebuild.hashing import sha256_file
from ebuild.packages.fetcher import FetchError, PackageFetcher
from ebuild.packages.recipe import PackageRecipe


def _seed(fetcher, files):
    """Put an archive of *files* in the download cache; return its recipe."""
    url = "https://example.com/demo-1.0.tar.gz"
    archive = fetcher._archive_path(
        PackageRecipe(name="demo", version="1.0", url=url, checksum="a" * 64)
    )
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "w:gz") as tar:
        for name, text in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(text)
            tar.addfile(member, io.BytesIO(text.encode("ascii")))
    return PackageRecipe(
        name="demo", version="1.0", url=url, checksum=sha256_file(archive)
    )


def _tree(root):
    return {
        p.relative_to(root).as_posix(): p.read_text(encoding="ascii")
        for p in root.rglob("*") if p.is_file()
    }


@pytest.fixture
def fetcher(tmp_path):
    return PackageFetcher(tmp_path / "_downloads")


def test_leftovers_of_the_previous_tree_are_gone(fetcher, tmp_path):
    src = tmp_path / "demo-1.0" / "src"
    fetcher.fetch(_seed(fetcher, {"demo/a.c": "1", "demo/old.c": "1"}), src)
    (src / "demo" / "a.o").write_text("built with the old flags", encoding="ascii")

    fetcher.fetch(_seed(fetcher, {"demo/a.c": "2"}), src)

    assert _tree(src) == {"demo/a.c": "2"}
    assert [p.name for p in src.parent.iterdir()] == ["src"]


def test_an_archive_without_a_top_level_directory(fetcher, tmp_path):
    src = tmp_path / "src"
    fetcher.fetch(_seed(fetcher, {"a.c": "1", "include/a.h": "1"}), src)
    fetcher.fetch(_seed(fetcher, {"a.c": "2", "include/b.h": "2"}), src)
    assert _tree(src) == {"a.c": "2", "include/b.h": "2"}


def test_a_failed_extraction_keeps_the_existing_tree(fetcher, tmp_path):
    src = tmp_path / "src"
    recipe = _seed(fetcher, {"demo/a.c": "1"})
    fetcher.fetch(recipe, src)

    archive = fetcher._archive_path(recipe)
    archive.write_bytes(b"not a gzip file")
    broken = PackageRecipe(
        name="demo", version="1.0", url=recipe.url, checksum=sha256_file(archive)
    )
    with pytest.raises(FetchError):
        fetcher.fetch(broken, src)
    assert _tree(src) == {"demo/a.c": "1"}
    assert [p.name for p in tmp_path.iterdir() if p.name.endswith(".new")] == []


def test_unrelated_entries_beside_the_source_are_not_touched(fetcher, tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "notes.txt").write_text("mine", encoding="ascii")
    fetcher.fetch(_seed(fetcher, {"demo/a.c": "1"}), src)
    assert _tree(src) == {"demo/a.c": "1", "notes.txt": "mine"}
