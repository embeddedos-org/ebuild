# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A remote index entry with ``"version": null`` is treated as having none.

``str(entry.get("version", "1.0.0"))`` covers a missing key only: a JSON
null is present, so ``.get()`` returns None and ``str()`` makes it the
truthy string "None". The synced recipe was then written and registered as
version "None", and ``ebuild search``/``info`` listed it as "None" too.
A null version must behave exactly like a missing one.
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import yaml

from ebuild.packages.index_sync import IndexSyncManager
from ebuild.packages.registry import create_registry
from ebuild.packages.repository import PackageRepository

_CHECKSUM = "sha256:" + "0" * 64


def _entry(name, **extra):
    entry = {
        "name": name,
        "url": f"https://example.com/{name}.tar.gz",
        "checksum": _CHECKSUM,
    }
    entry.update(extra)
    return entry


def _sync(tmp_path, entries):
    mgr = IndexSyncManager(index_dir=tmp_path / "index")
    raw_json = json.dumps(entries).encode("utf-8")
    mock_resp = MagicMock()
    mock_resp.read.return_value = raw_json
    mock_resp.headers = {"Content-Length": str(len(raw_json))}
    mock_resp.__enter__.return_value = mock_resp
    with patch("urllib.request.urlopen", return_value=mock_resp):
        res = mgr.sync(url="https://example.com/index.json", force=True)
    return mgr, res


def test_null_version_is_synced_like_a_missing_version(tmp_path):
    mgr, res = _sync(tmp_path, [
        _entry("nullver", version=None),
        _entry("nover"),
    ])

    assert res.package_count == 2
    null_recipe = yaml.safe_load((mgr.recipes_dir / "nullver.yaml").read_text(encoding="utf-8"))
    missing_recipe = yaml.safe_load((mgr.recipes_dir / "nover.yaml").read_text(encoding="utf-8"))
    assert null_recipe["version"] == missing_recipe["version"] == "1.0.0"

    registry = create_registry(mgr.recipes_dir)
    assert registry.get("nullver").version == "1.0.0"
    assert registry.get("nullver", "None") is None


def test_repository_lists_null_version_like_a_missing_version(tmp_path):
    mgr, _ = _sync(tmp_path, [
        _entry("nullver", version=None),
        _entry("nover"),
    ])

    repo = PackageRepository()
    assert repo.load_index(mgr.packages_json) == 2

    assert repo.info("nullver").version == repo.info("nover").version == "0.0.0"
