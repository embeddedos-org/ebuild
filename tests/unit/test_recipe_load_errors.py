# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""One unreadable recipe must not take down the whole registry.

``PackageRegistry.scan()`` skips a recipe that raises ``RecipeError``, so a
bad recipe file costs only itself. Three kinds of bad file raised something
else and aborted the scan, which made ``ebuild build``, ``ebuild add`` and
``ebuild list-packages`` fail for every package in the project:

* a file that is not valid YAML raised ``yaml.YAMLError``;
* a file that is not UTF-8 raised ``UnicodeDecodeError``;
* a blank ``checksum:`` (YAML null) raised ``AttributeError`` from
  ``normalize_checksum(None)``. The same null from a synced index entry
  escaped ``IndexSync``'s ``(RecipeError, ValueError)`` handler.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from ebuild.packages.index_sync import IndexSyncManager
from ebuild.packages.recipe import (
    RecipeError,
    load_recipe,
    load_recipe_from_string,
    parse_recipe,
)
from ebuild.packages.registry import create_registry

_SHA = "0" * 64

_GOOD = (
    "package: zlib\n"
    'version: "1.3.1"\n'
    "url: https://example.com/zlib.tar.gz\n"
    f"checksum: sha256:{_SHA}\n"
)


def _registry_with(tmp_path: Path, name: str, content: bytes):
    (tmp_path / "zlib.yaml").write_text(_GOOD, encoding="utf-8")
    (tmp_path / name).write_bytes(content)
    return create_registry(tmp_path)


def test_scan_skips_recipe_that_is_not_yaml(tmp_path: Path) -> None:
    registry = _registry_with(
        tmp_path, "broken.yaml", b'package: broken\nversion: "1.0"\nurl: [unclosed\n'
    )

    assert [r.name for r in registry.list_packages()] == ["zlib"]


def test_scan_skips_recipe_that_is_not_utf8(tmp_path: Path) -> None:
    registry = _registry_with(
        tmp_path, "latin1.yaml", 'package: caf\xe9\nversion: "1.0"\n'.encode("latin-1")
    )

    assert [r.name for r in registry.list_packages()] == ["zlib"]


def test_scan_keeps_recipe_with_blank_checksum(tmp_path: Path) -> None:
    registry = _registry_with(
        tmp_path,
        "nosum.yaml",
        b'package: nosum\nversion: "1.0"\nurl: https://example.com/n.tgz\nchecksum:\n',
    )

    assert [r.name for r in registry.list_packages()] == ["nosum", "zlib"]
    # No checksum, not the string "None": the fetcher refuses to download it.
    assert registry.get("nosum").checksum == ""


def test_load_recipe_reports_invalid_yaml_as_recipe_error(tmp_path: Path) -> None:
    path = tmp_path / "broken.yaml"
    path.write_text("package: broken\nurl: [unclosed\n", encoding="utf-8")

    with pytest.raises(RecipeError, match="not valid YAML"):
        load_recipe(path)


def test_load_recipe_from_string_reports_invalid_yaml_as_recipe_error() -> None:
    with pytest.raises(RecipeError, match="not valid YAML"):
        load_recipe_from_string("package: broken\nurl: [unclosed\n")


def test_null_checksum_in_index_entry_means_no_checksum() -> None:
    # IndexSync builds its dict with entry.get("checksum", ""), which is None
    # when the index carries "checksum": null.
    recipe = parse_recipe(
        {
            "package": "zlib",
            "version": "1.3.1",
            "url": "https://example.com/zlib.tar.gz",
            "checksum": None,
        }
    )

    assert recipe.checksum == ""


def test_index_sync_survives_null_checksum_entry(tmp_path: Path) -> None:
    raw_json = json.dumps(
        [
            {
                "name": "nullsum-pkg",
                "version": "1.0.0",
                "url": "https://example.com/nullsum-pkg-1.0.0.tar.gz",
                "checksum": None,
            },
            {
                "name": "zlib",
                "version": "1.3.1",
                "url": "https://example.com/zlib.tar.gz",
                "checksum": f"sha256:{_SHA}",
            },
        ]
    ).encode("utf-8")
    mock_resp = MagicMock()
    mock_resp.read.return_value = raw_json
    mock_resp.headers = {"Content-Length": str(len(raw_json))}
    mock_resp.__enter__.return_value = mock_resp
    mgr = IndexSyncManager(index_dir=tmp_path)

    with patch("urllib.request.urlopen", return_value=mock_resp):
        mgr.sync(url="https://example.com/index.json", force=True)

    assert (mgr.recipes_dir / "zlib.yaml").is_file()
    assert load_recipe(mgr.recipes_dir / "nullsum-pkg.yaml").checksum == ""


def test_non_string_checksum_is_a_recipe_error() -> None:
    with pytest.raises(RecipeError, match="is not a sha256 digest"):
        parse_recipe(
            {
                "package": "zlib",
                "version": "1.3.1",
                "url": "https://example.com/zlib.tar.gz",
                "checksum": 12345,
            }
        )
