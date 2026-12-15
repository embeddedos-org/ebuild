# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""build.yaml versions must be read as written, like recipe versions.

YAML reads ``version: 1.10`` as the float 1.1 and ``version: 01`` as the int
1. load_config() took ``str()`` of the parsed value, so a project asking for
zlib 1.10 asked for "1.1" and failed with "Package 'zlib' v1.1 not found"
against a recipe that says ``version: 1.10`` (which the recipe loader already
keeps as "1.10").
"""

import pytest

from ebuild.core.config import load_config
from ebuild.packages.registry import PackageRegistry
from ebuild.packages.resolver import PackageResolver


def _load(tmp_path, text):
    path = tmp_path / "build.yaml"
    path.write_text(text, encoding="utf-8")
    return load_config(path)


def test_numeric_project_and_package_versions_keep_source_text(tmp_path):
    cfg = _load(
        tmp_path,
        "project:\n"
        "  name: demo\n"
        "  version: 2.10\n"
        "packages:\n"
        "  - name: zlib\n"
        "    version: 1.10\n"
        "  - name: tiny\n"
        "    version: 01\n",
    )

    assert cfg.version == "2.10"
    assert [(p.name, p.version) for p in cfg.packages] == [
        ("zlib", "1.10"),
        ("tiny", "01"),
    ]


def test_flat_format_project_version_keeps_source_text(tmp_path):
    cfg = _load(tmp_path, "name: demo\nversion: 3.20\n")

    assert cfg.version == "3.20"


@pytest.mark.parametrize(
    "written, expected",
    [("'1.10'", "1.10"), ('"2.0.1"', "2.0.1"), ("1.2.13", "1.2.13")],
)
def test_string_versions_unchanged(tmp_path, written, expected):
    cfg = _load(
        tmp_path,
        f"name: demo\nversion: {written}\npackages:\n  - name: zlib\n    version: {written}\n",
    )

    assert cfg.version == expected
    assert cfg.packages[0].version == expected


def test_missing_versions_unchanged(tmp_path):
    cfg = _load(tmp_path, "name: demo\npackages:\n  - name: zlib\n")

    assert cfg.version == "0.0.0"
    assert cfg.packages[0].version is None


def test_numeric_package_version_resolves_against_numeric_recipe(tmp_path):
    recipes = tmp_path / "recipes"
    recipes.mkdir()
    for version in ("1.9", "1.10"):
        (recipes / f"zlib-{version}.yaml").write_text(
            "package: zlib\n"
            f"version: {version}\n"
            "url: https://example.invalid/zlib.tar.gz\n",
            encoding="utf-8",
        )
    registry = PackageRegistry()
    registry.add_search_path(recipes)
    registry.scan()

    cfg = _load(
        tmp_path,
        "name: demo\npackages:\n  - name: zlib\n    version: 1.10\n",
    )
    requested = [{"name": p.name, "version": p.version} for p in cfg.packages]
    resolved = PackageResolver(registry).resolve(requested)

    assert [(r.name, r.version) for r in resolved] == [("zlib", "1.10")]
