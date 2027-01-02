# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A recipe's name and version must each be a single safe path component.

``PackageRecipe.slug`` is ``f"{name}-{version}"`` and is joined onto the
package cache and download directories. ``validate()`` used to accept any
non-empty version, so a version such as ``"../../../../escaped"`` (from a
local recipe or a synced remote index entry) sent downloads, extraction,
builds and ``PackageCache.clean()`` outside ``_build/packages``.
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from ebuild.packages.index_sync import IndexSyncManager
from ebuild.packages.recipe import RecipeError, parse_recipe

_SHA = "0" * 64

_UNSAFE = ["../x", "../../../../escaped", "a/b", "a\\b", "..", ".", "1.0\n", "1.0."]


def _raw(name: str = "zlib", version: str = "1.3.1") -> dict:
    return {
        "package": name,
        "version": version,
        "url": "https://example.com/pkg.tar.gz",
        "checksum": f"sha256:{_SHA}",
    }


@pytest.mark.parametrize("version", _UNSAFE)
def test_unsafe_version_is_rejected(version: str) -> None:
    with pytest.raises(RecipeError, match="version"):
        parse_recipe(_raw(version=version))


@pytest.mark.parametrize("name", _UNSAFE)
def test_unsafe_name_is_rejected(name: str) -> None:
    with pytest.raises(RecipeError, match="name"):
        parse_recipe(_raw(name=name))


@pytest.mark.parametrize(
    "version", ["1.2.13", "v9.2.2", "0.4.9.1", "11.1.0", "1.0.0-rc1", "2.0+git"]
)
def test_shipped_style_versions_are_accepted(version: str) -> None:
    recipe = parse_recipe(_raw(version=version))
    assert recipe.slug == f"zlib-{version}"


def test_index_sync_skips_entry_with_traversal_version(tmp_path) -> None:
    mgr = IndexSyncManager(index_dir=tmp_path / "index")
    sample_index = [
        {
            "name": "good-pkg",
            "version": "1.0.0",
            "url": "https://example.com/good.tar.gz",
            "checksum": f"sha256:{_SHA}",
        },
        {
            "name": "evil",
            "version": "../../../../escaped",
            "url": "https://example.com/evil.tar.gz",
            "checksum": f"sha256:{_SHA}",
        },
    ]
    raw_json = json.dumps(sample_index).encode("utf-8")
    mock_resp = MagicMock()
    mock_resp.read.return_value = raw_json
    mock_resp.headers = {"Content-Length": str(len(raw_json))}
    mock_resp.__enter__.return_value = mock_resp

    with patch("urllib.request.urlopen", return_value=mock_resp):
        res = mgr.sync(url="https://example.com/index.json", force=True)

    assert res.package_count == 1
    assert (mgr.recipes_dir / "good-pkg.yaml").is_file()
    assert not (mgr.recipes_dir / "evil.yaml").exists()
