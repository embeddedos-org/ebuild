# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Recipe loading: field types, numeric versions, unreadable paths, warnings.

Each of these let one recipe file break or silently distort the registry:

* a non-string ``url:`` raised AttributeError from ``url.startswith()``, and a
  non-string ``package:`` raised TypeError from the registry's name sort or
  dict key -- neither is RecipeError, so the whole scan aborted. A
  non-string ``description:`` loaded, then crashed ``ebuild search`` on
  ``.lower()``;
* YAML reads ``version: 1.10`` as the float 1.1 and ``version: 01`` as the
  int 1, so the recipe registered a version it does not state, and 1.10
  sorted below 1.9;
* a path that matches ``*.yaml`` but cannot be read (a directory) raised
  OSError out of ``scan()``;
* a recipe that failed to load was skipped without a word.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from ebuild.packages.recipe import (
    RecipeError,
    load_recipe,
    load_recipe_from_string,
    parse_recipe,
)
from ebuild.packages.registry import PackageRegistry, create_registry
from ebuild.packages.repository import PackageRepository

_GOOD = 'package: zlib\nversion: "1.3.1"\nurl: https://example.com/z.tgz\n'
_URL = "https://example.com/a.tgz"


def _registry_with(tmp_path: Path, content: str):
    (tmp_path / "zlib.yaml").write_text(_GOOD, encoding="utf-8")
    (tmp_path / "other.yaml").write_text(content, encoding="utf-8")
    return create_registry(tmp_path)


# --- non-string fields ------------------------------------------------------


@pytest.mark.parametrize(
    "content",
    [
        'package: a\nversion: "1"\nurl: 123\n',
        f'package: a\nversion: "1"\nurl: [{_URL}]\n',
        f'package: 123\nversion: "1"\nurl: {_URL}\n',
        f'package: [a]\nversion: "1"\nurl: {_URL}\n',
        f'package: a\nversion: "1"\nurl: {_URL}\ndescription: 123\n',
        f'package: a\nversion: "1"\nurl: {_URL}\nlicense: [MIT]\n',
    ],
    ids=["url-int", "url-list", "name-int", "name-list", "desc-int", "lic-list"],
)
def test_scan_skips_recipe_with_non_string_field(
    tmp_path: Path, content: str
) -> None:
    registry = _registry_with(tmp_path, content)

    assert [r.name for r in registry.list_packages()] == ["zlib"]


@pytest.mark.parametrize("field", ["url", "description", "license"])
def test_non_string_field_is_a_recipe_error(field: str) -> None:
    raw = {"package": "a", "version": "1", "url": _URL, field: 123}

    with pytest.raises(RecipeError, match=f"'{field}' must be a string"):
        parse_recipe(raw)


def test_non_string_name_under_legacy_key_is_a_recipe_error() -> None:
    with pytest.raises(RecipeError, match="must be a string"):
        parse_recipe({"name": 123, "version": "1", "url": _URL})


def test_legacy_name_and_build_system_keys_still_read() -> None:
    recipe = parse_recipe(
        {"name": "a", "version": "1", "url": _URL, "build_system": "make"}
    )

    assert (recipe.name, recipe.build_system) == ("a", "make")


def test_blank_text_fields_mean_their_default() -> None:
    recipe = load_recipe_from_string(
        f'package: a\nversion: "1"\nurl: {_URL}\n'
        "build:\ndescription:\nlicense:\n"
    )

    assert (recipe.build_system, recipe.description, recipe.license) == (
        "cmake",
        "",
        "",
    )


def test_blank_url_is_still_a_missing_url() -> None:
    with pytest.raises(RecipeError, match="must have a 'url' field"):
        load_recipe_from_string('package: a\nversion: "1"\nurl:\n')


def test_search_survives_a_recipe_with_non_string_description(
    tmp_path: Path,
) -> None:
    (tmp_path / "zlib.yaml").write_text(_GOOD, encoding="utf-8")
    (tmp_path / "bad.yaml").write_text(
        f'package: bad\nversion: "1"\nurl: {_URL}\ndescription: 123\n',
        encoding="utf-8",
    )
    repo = PackageRepository()
    repo.add_recipe_directory(tmp_path)

    assert [p.name for p in repo.search("z")] == ["zlib"]


# --- numeric versions -------------------------------------------------------


@pytest.mark.parametrize(
    "written, expected",
    [
        ("1.10", "1.10"),
        ("01", "01"),
        ("2.6", "2.6"),
        ("2", "2"),
        ('"1.10"', "1.10"),
        ("1.10.0", "1.10.0"),
        ("v1.10", "v1.10"),
    ],
)
def test_version_is_read_as_written(written: str, expected: str) -> None:
    recipe = load_recipe_from_string(
        f"package: a\nversion: {written}\nurl: {_URL}\n"
    )

    assert recipe.version == expected


def test_unquoted_version_in_file_is_read_as_written(tmp_path: Path) -> None:
    path = tmp_path / "a.yaml"
    path.write_text(f"package: a\nversion: 1.10\nurl: {_URL}\n", encoding="utf-8")

    assert load_recipe(path).version == "1.10"


def test_unquoted_1_10_sorts_above_1_9(tmp_path: Path) -> None:
    (tmp_path / "a19.yaml").write_text(
        f"package: a\nversion: 1.9\nurl: {_URL}\n", encoding="utf-8"
    )
    (tmp_path / "a110.yaml").write_text(
        f"package: a\nversion: 1.10\nurl: {_URL}\n", encoding="utf-8"
    )

    assert create_registry(tmp_path).get("a").version == "1.10"


@pytest.mark.parametrize(
    "mapping, expected",
    [
        ('version: 1.10\nversion: "2"\n', "2"),
        ('version: "2"\nversion: 1.10\n', "1.10"),
        ('<<: {version: 1.10}\nversion: "3"\n', "3"),
        ("<<: {version: 1.10}\n", "1.10"),
    ],
    ids=["dup-string-last", "dup-number-last", "merge-overridden", "merge-only"],
)
def test_version_follows_the_key_yaml_keeps(mapping: str, expected: str) -> None:
    # The value safe_load keeps for a repeated or merged key is the last
    # one; only that one may have its source text restored.
    recipe = load_recipe_from_string(f"package: a\nurl: {_URL}\n{mapping}")

    assert recipe.version == expected


def test_null_version_is_still_rejected() -> None:
    with pytest.raises(RecipeError, match="must have a 'version' field"):
        load_recipe_from_string(f"package: a\nversion: ~\nurl: {_URL}\n")


def test_only_the_version_value_keeps_its_source_text() -> None:
    # Other numbers parse as safe_load parses them: a float in an argument
    # list is still not a string, and is still refused.
    with pytest.raises(RecipeError, match="must contain only strings"):
        load_recipe_from_string(
            f'package: a\nversion: "1"\nurl: {_URL}\nconfigure_args: [1.10]\n'
        )


# --- unreadable paths and warnings -----------------------------------------


def test_scan_skips_unreadable_path(tmp_path: Path) -> None:
    (tmp_path / "zlib.yaml").write_text(_GOOD, encoding="utf-8")
    (tmp_path / "dir.yaml").mkdir()

    registry = create_registry(tmp_path)

    assert [r.name for r in registry.list_packages()] == ["zlib"]


def test_scan_warns_about_each_skipped_recipe(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "zlib.yaml").write_text(_GOOD, encoding="utf-8")
    (tmp_path / "broken.yaml").write_text("package: [unclosed\n", encoding="utf-8")
    (tmp_path / "dir.yaml").mkdir()

    with caplog.at_level(logging.WARNING, logger="ebuild.packages.registry"):
        create_registry(tmp_path)

    skipped = [r.getMessage() for r in caplog.records]
    assert len(skipped) == 2
    assert any("broken.yaml" in m for m in skipped)
    assert any("dir.yaml" in m for m in skipped)


def test_scan_is_quiet_when_every_recipe_loads(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "zlib.yaml").write_text(_GOOD, encoding="utf-8")

    with caplog.at_level(logging.WARNING, logger="ebuild.packages.registry"):
        create_registry(tmp_path)

    assert caplog.records == []


def test_scan_loads_yml_after_sorted_yaml(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``*.yml`` files load too, after every ``*.yaml`` file, each in name order.

    Within one search path the first recipe registered for a name and version
    wins, so this order decides which of two duplicates is used.
    """
    for filename in ("z.yaml", "m.yaml", "a.yml"):
        (tmp_path / filename).write_text(
            f'package: zlib\nversion: "1.3.1"\nurl: {_URL}\n'
            f"description: from {filename}\n",
            encoding="utf-8",
        )
    (tmp_path / "lz4.yml").write_text(
        f'package: lz4\nversion: "1.9.4"\nurl: {_URL}\n', encoding="utf-8"
    )
    (tmp_path / "broken.yml").write_text("package: [unclosed\n", encoding="utf-8")

    registry = PackageRegistry()
    registry.add_search_path(tmp_path)
    with caplog.at_level(logging.WARNING, logger="ebuild.packages.registry"):
        count = registry.scan()

    assert count == 4
    assert registry.get("zlib", "1.3.1").description == "from m.yaml"
    assert registry.get("lz4") is not None
    skipped = [r.getMessage() for r in caplog.records]
    assert len(skipped) == 1
    assert "broken.yml" in skipped[0]
