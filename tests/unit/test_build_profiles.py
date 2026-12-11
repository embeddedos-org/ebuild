# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests for ebuild.packages.profiles — composable build profiles.

Covers profile validation, YAML loading, lookup across builtin and custom
directories, and resolution of ``extends`` inheritance chains.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from ebuild.packages.profiles import (
    BUILTIN_PROFILES,
    BuildProfile,
    ProfileError,
    get_profile,
    load_profile,
    resolve_profile,
)


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


# ── BuildProfile.effective_packages ─────────────────────────────────


def test_effective_packages_without_parent_is_own_packages_minus_excludes():
    profile = BuildProfile(name="p", packages=["a", "b", "c"], exclude=["c"])

    assert profile.effective_packages() == {"a", "b"}


def test_effective_packages_merges_parent_and_child_excludes_parent_package():
    parent = BuildProfile(name="base", packages=["core", "net", "fs"])
    child = BuildProfile(name="child", packages=["ai"], exclude=["net"])

    assert child.effective_packages(parent) == {"core", "fs", "ai"}


def test_effective_packages_deduplicates_shared_packages():
    parent = BuildProfile(name="base", packages=["core", "hal"])
    child = BuildProfile(name="child", packages=["core", "core"])

    assert child.effective_packages(parent) == {"core", "hal"}


def test_effective_packages_of_empty_profile_is_empty():
    assert BuildProfile(name="empty").effective_packages() == set()


# ── BuildProfile.validate ───────────────────────────────────────────


def test_validate_rejects_missing_name():
    with pytest.raises(ProfileError, match="name"):
        BuildProfile(name="").validate()


def test_validate_rejects_package_both_included_and_excluded():
    profile = BuildProfile(name="bad", packages=["core", "net"], exclude=["net"])

    with pytest.raises(ProfileError, match="net"):
        profile.validate()


def test_validate_accepts_disjoint_lists():
    BuildProfile(name="ok", packages=["core"], exclude=["net"]).validate()


@pytest.mark.parametrize("name", sorted(BUILTIN_PROFILES))
def test_every_builtin_profile_is_valid_and_named_after_its_key(name):
    profile = BUILTIN_PROFILES[name]

    profile.validate()
    assert profile.name == name
    assert "core" in profile.effective_packages()


def test_safety_profile_turns_on_safety_variables():
    variables = BUILTIN_PROFILES["safety"].variables

    assert variables["EOS_SAFETY_CRITICAL"] == "ON"
    assert variables["EOS_MPU_ENABLED"] == "ON"


# ── load_profile ────────────────────────────────────────────────────


def test_load_profile_reads_all_fields(tmp_path):
    path = _write(
        tmp_path / "custom.yaml",
        "profile: custom\n"
        "description: Custom one\n"
        "packages: [core, hal]\n"
        "exclude: [ai]\n"
        "extends: minimal\n"
        "variables:\n"
        "  EOS_X: 'ON'\n",
    )

    profile = load_profile(path)

    assert profile == BuildProfile(
        name="custom",
        description="Custom one",
        packages=["core", "hal"],
        exclude=["ai"],
        extends="minimal",
        variables={"EOS_X": "ON"},
    )


def test_load_profile_accepts_name_key_as_fallback(tmp_path):
    path = _write(tmp_path / "p.yaml", "name: by-name\npackages: [core]\n")

    assert load_profile(path).name == "by-name"


def test_load_profile_accepts_str_path(tmp_path):
    path = _write(tmp_path / "p.yaml", "profile: s\n")

    assert load_profile(str(path)).name == "s"


def test_load_profile_missing_file_raises_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_profile(tmp_path / "absent.yaml")


@pytest.mark.parametrize("body", ["", "- a\n- b\n", "just a string\n"])
def test_load_profile_rejects_non_mapping_documents(tmp_path, body):
    path = _write(tmp_path / "p.yaml", body)

    with pytest.raises(ProfileError, match="Invalid profile format"):
        load_profile(path)


def test_load_profile_without_name_is_rejected(tmp_path):
    path = _write(tmp_path / "p.yaml", "packages: [core]\n")

    with pytest.raises(ProfileError, match="name"):
        load_profile(path)


def test_load_profile_validates_overlap(tmp_path):
    path = _write(tmp_path / "p.yaml", "profile: p\npackages: [a]\nexclude: [a]\n")

    with pytest.raises(ProfileError):
        load_profile(path)


def test_load_profile_reads_non_ascii_text(tmp_path):
    path = _write(tmp_path / "p.yaml", "profile: p\ndescription: à la carte — ✓\n")

    assert load_profile(path).description == "à la carte — ✓"


@pytest.mark.parametrize(
    "key, value",
    [
        ("packages", ""),          # "packages:" with no value loads as None
        ("exclude", ""),
        ("packages", " core"),     # a bare string, not a list
        ("exclude", " {a: 1}"),
        ("packages", " [core, 3]"),  # a non-string item
    ],
)
def test_load_profile_rejects_list_field_that_is_not_a_list_of_strings(tmp_path, key, value):
    """Regression: a null list crashed with TypeError, and a bare string was
    accepted and later split into characters by the set arithmetic."""
    path = _write(tmp_path / "p.yaml", f"profile: p\n{key}:{value}\n")

    with pytest.raises(ProfileError, match=f"'{key}' must be a list") as excinfo:
        load_profile(path)

    assert str(path) in str(excinfo.value)


def test_empty_list_message_suggests_the_fix(tmp_path):
    path = _write(tmp_path / "p.yaml", "profile: p\nexclude:\n")

    with pytest.raises(ProfileError, match=r"write 'exclude: \[\]' for none"):
        load_profile(path)


def test_non_string_item_is_named(tmp_path):
    path = _write(tmp_path / "p.yaml", "profile: p\npackages: [core, 3]\n")

    with pytest.raises(ProfileError, match="3 is not a name"):
        load_profile(path)


@pytest.mark.parametrize("value", [" [minimal]", " {a: 1}", " 3"])
def test_load_profile_rejects_extends_that_is_not_one_name(tmp_path, value):
    """Regression: a list or mapping crashed get_profile() with
    TypeError: unhashable type."""
    path = _write(tmp_path / "p.yaml", f"profile: p\nextends:{value}\n")

    with pytest.raises(ProfileError, match="'extends' must be a single profile name"):
        load_profile(path)


def test_empty_extends_still_means_no_parent(tmp_path):
    _write(tmp_path / "p.yaml", "profile: p\nextends:\npackages: [core]\n")

    resolved = resolve_profile("p", [tmp_path])

    assert resolved.extends == ""
    assert resolved.packages == ["core"]


@pytest.mark.parametrize("value", ["", " [A, B]", " ON"])
def test_load_profile_rejects_variables_that_are_not_a_mapping(tmp_path, value):
    path = _write(tmp_path / "p.yaml", f"profile: p\nvariables:{value}\n")

    with pytest.raises(ProfileError, match="'variables' must be a mapping"):
        load_profile(path)


def test_load_profile_accepts_empty_lists_and_mapping(tmp_path):
    path = _write(tmp_path / "p.yaml", "profile: p\npackages: []\nexclude: []\nvariables: {}\n")

    profile = load_profile(path)

    assert (profile.packages, profile.exclude, profile.variables) == ([], [], {})


# ── get_profile ─────────────────────────────────────────────────────


def test_get_profile_returns_builtin():
    assert get_profile("minimal") is BUILTIN_PROFILES["minimal"]


def test_builtin_shadows_custom_file_of_the_same_name(tmp_path):
    _write(tmp_path / "minimal.yaml", "profile: minimal\npackages: [other]\n")

    assert get_profile("minimal", [tmp_path]) is BUILTIN_PROFILES["minimal"]


@pytest.mark.parametrize("ext", [".yaml", ".yml"])
def test_get_profile_finds_custom_profile_by_extension(tmp_path, ext):
    _write(tmp_path / f"board{ext}", "profile: board\npackages: [core]\n")

    assert get_profile("board", [tmp_path]).packages == ["core"]


def test_get_profile_prefers_yaml_over_yml_in_one_directory(tmp_path):
    _write(tmp_path / "b.yaml", "profile: b\npackages: [from-yaml]\n")
    _write(tmp_path / "b.yml", "profile: b\npackages: [from-yml]\n")

    assert get_profile("b", [tmp_path]).packages == ["from-yaml"]


def test_get_profile_searches_directories_in_order(tmp_path):
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir()
    second.mkdir()
    _write(second / "b.yaml", "profile: b\npackages: [second]\n")

    assert get_profile("b", [first, second]).packages == ["second"]

    _write(first / "b.yaml", "profile: b\npackages: [first]\n")
    assert get_profile("b", [first, second]).packages == ["first"]


def test_get_profile_unknown_name_lists_builtins():
    with pytest.raises(ProfileError) as excinfo:
        get_profile("nope")

    message = str(excinfo.value)
    assert "nope" in message
    for name in BUILTIN_PROFILES:
        assert name in message


def test_get_profile_unknown_name_with_custom_dirs_raises(tmp_path):
    with pytest.raises(ProfileError):
        get_profile("nope", [tmp_path])


# ── resolve_profile (integration: files + builtins + inheritance) ──


def test_resolve_profile_without_extends_returns_profile_unchanged():
    assert resolve_profile("standard") is BUILTIN_PROFILES["standard"]


def test_resolve_profile_merges_custom_child_onto_builtin_parent(tmp_path):
    _write(
        tmp_path / "board.yaml",
        "profile: board\n"
        "extends: safety\n"
        "packages: [can]\n"
        "exclude: [ota]\n"
        "variables:\n"
        "  EOS_STACK_CANARY: 'OFF'\n"
        "  EOS_BOARD: x\n",
    )

    resolved = resolve_profile("board", [tmp_path])

    expected = (set(BUILTIN_PROFILES["safety"].packages) | {"can"}) - {"ota"}
    assert resolved.name == "board"
    assert resolved.packages == sorted(expected)
    assert resolved.exclude == []
    assert resolved.extends == ""
    # Child variables override the parent's; parent-only ones survive.
    assert resolved.variables["EOS_STACK_CANARY"] == "OFF"
    assert resolved.variables["EOS_SAFETY_CRITICAL"] == "ON"
    assert resolved.variables["EOS_BOARD"] == "x"


def test_resolve_profile_follows_multi_level_chain(tmp_path):
    _write(tmp_path / "mid.yaml", "profile: mid\nextends: minimal\npackages: [crypto, net]\n")
    _write(tmp_path / "leaf.yaml", "profile: leaf\nextends: mid\npackages: [ui]\nexclude: [net]\n")

    resolved = resolve_profile("leaf", [tmp_path])

    assert resolved.packages == sorted({"core", "hal", "drivers", "crypto", "ui"})


def test_resolve_profile_does_not_mutate_builtin_parent(tmp_path):
    before = list(BUILTIN_PROFILES["minimal"].packages)
    _write(tmp_path / "c.yaml", "profile: c\nextends: minimal\nexclude: [hal]\n")

    resolve_profile("c", [tmp_path])

    assert BUILTIN_PROFILES["minimal"].packages == before


def test_resolve_profile_with_missing_parent_raises(tmp_path):
    _write(tmp_path / "orphan.yaml", "profile: orphan\nextends: ghost\n")

    with pytest.raises(ProfileError, match="ghost"):
        resolve_profile("orphan", [tmp_path])


def test_resolve_profile_rejects_extends_cycle(tmp_path):
    """Regression: a cycle recursed until RecursionError."""
    _write(tmp_path / "a.yaml", "profile: a\nextends: b\n")
    _write(tmp_path / "b.yaml", "profile: b\nextends: a\n")

    with pytest.raises(ProfileError, match="inheritance cycle: a -> b -> a"):
        resolve_profile("a", [tmp_path])


def test_resolve_profile_rejects_self_extension(tmp_path):
    _write(tmp_path / "a.yaml", "profile: a\nextends: a\n")

    with pytest.raises(ProfileError, match="inheritance cycle: a -> a"):
        resolve_profile("a", [tmp_path])


def test_cycle_message_names_only_the_profiles_on_the_cycle(tmp_path):
    _write(tmp_path / "leaf.yaml", "profile: leaf\nextends: a\n")
    _write(tmp_path / "a.yaml", "profile: a\nextends: b\n")
    _write(tmp_path / "b.yaml", "profile: b\nextends: a\n")

    with pytest.raises(ProfileError) as excinfo:
        resolve_profile("leaf", [tmp_path])

    assert str(excinfo.value).endswith("cycle: a -> b -> a")


def test_reusing_a_parent_in_separate_resolutions_is_not_a_cycle(tmp_path):
    _write(tmp_path / "c1.yaml", "profile: c1\nextends: minimal\n")
    _write(tmp_path / "c2.yaml", "profile: c2\nextends: c1\n")

    assert resolve_profile("c2", [tmp_path]).packages == resolve_profile("c1", [tmp_path]).packages
