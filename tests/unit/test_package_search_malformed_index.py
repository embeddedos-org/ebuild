# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""One malformed entry in the synced index does not break `ebuild search`.

`update-index` caches the entries it was sent. It skips a recipe whose
``license`` is a list, but the raw entry stays in packages.json, and every
later search raised AttributeError on it until the cache was deleted.
"""

import json

import pytest
from click.testing import CliRunner

from ebuild.cli.commands import cli
from ebuild.packages.index_sync import IndexSyncManager
from ebuild.packages.repository import PackageRepository

GOOD = {"name": "goodpkg", "version": "1.0", "license": "MIT"}


@pytest.fixture
def index_dir(tmp_path, monkeypatch):
    path = tmp_path / "index"
    path.mkdir()
    monkeypatch.setenv("EBUILD_INDEX_PATH", str(path))
    monkeypatch.chdir(tmp_path)
    return path


def _search(*args):
    result = CliRunner().invoke(cli, ["search", *args])
    assert result.exception is None, repr(result.exception)
    return result.output


@pytest.mark.parametrize("field, value", [
    ("description", 5),
    ("license", ["MIT", "Apache-2.0"]),
    ("build_system", 7),
    ("url", {"https": "example.com"}),
    ("dependencies", "zlib"),
])
def test_a_wrong_type_skips_that_entry_only(index_dir, field, value):
    bad = {"name": "badpkg", "version": "1.0", field: value}
    (index_dir / "packages.json").write_text(json.dumps([bad, GOOD]), encoding="utf-8")

    for args in (["pkg"], ["--license", "mit"], ["--build-system", "cmake"]):
        output = _search(*args)
        assert "goodpkg" in output
        assert "badpkg v" not in output


def test_null_fields_still_read_as_absent(index_dir):
    entry = {"name": "nulls", "version": "1.0", "description": None, "license": None,
             "build_system": None, "url": None, "checksum": None, "dependencies": None}
    index = index_dir / "packages.json"
    index.write_text(json.dumps([entry]), encoding="utf-8")

    repo = PackageRepository()
    assert repo.load_index(index) == 1
    info = repo.info("nulls")
    assert (info.url, info.checksum, info.dependencies) == ("", "", [])
    assert info.build_system == "cmake"


def test_an_index_that_is_not_utf8_reads_as_missing(index_dir):
    (index_dir / "packages.json").write_bytes(b'[{"name": "goodpkg\xff"}]')
    assert "No packages found" in _search("goodpkg")
    assert IndexSyncManager(index_dir).load_cached_entries() == []
