# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Package recipe format — YAML-based descriptions of external dependencies.

Each recipe defines how to fetch, verify, and build an external library
(e.g., zlib, openssl) for use in ebuild projects.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import re

import yaml


class RecipeError(Exception):
    """Raised when a package recipe is invalid or cannot be loaded."""


def normalize_checksum(value: str) -> str:
    """Canonical form of a SHA-256 digest: stripped and lower-case.

    A digest is a number, not a string: ``AB..`` and ``ab..`` are the same
    pin. ``hashlib.hexdigest()`` emits lower case, and digests are also
    compared against values recorded elsewhere (the lockfile, a build-cache
    marker), so every such comparison has to agree on one form. Normalising
    here keeps that decision in one place instead of at each comparison.
    """
    return value.strip().lower()


@dataclass
class PackageRecipe:
    """Description of an external library package."""

    name: str
    version: str
    url: str
    checksum: str = ""
    build_system: str = "cmake"
    dependencies: List[str] = field(default_factory=list)
    patches: List[str] = field(default_factory=list)
    configure_args: List[str] = field(default_factory=list)
    build_args: List[str] = field(default_factory=list)
    install_args: List[str] = field(default_factory=list)
    description: str = ""
    license: str = ""

    VALID_BUILD_SYSTEMS = ("cmake", "autoconf", "make", "meson", "custom")

    def __post_init__(self) -> None:
        # Canonicalise the pin as it enters the object, so the fetcher, the
        # lockfile check and the build cache all compare the same bytes.
        self.checksum = normalize_checksum(self.checksum)

    #: A bare SHA-256 digest, with or without the "sha256:" prefix.
    _SHA256_RE = re.compile(r"^(?:sha256:)?[0-9a-fA-F]{64}$")

    #: A name or version is joined onto cache and download directories via
    #: ``slug``, so each must be one path component: no separators, no "..",
    #: and no trailing "." (Windows drops it, so "1.0." would share 1.0's dirs).
    _PATH_COMPONENT_RE = re.compile(r"[A-Za-z0-9._+-]+")

    @property
    def slug(self) -> str:
        """Unique identifier: name-version."""
        return f"{self.name}-{self.version}"

    def validate(self) -> None:
        """Validate recipe fields."""
        if not self.name:
            raise RecipeError("Package recipe must have a 'package' (name) field.")
        if not self.version:
            raise RecipeError(f"Package '{self.name}' must have a 'version' field.")
        if not self.url:
            raise RecipeError(f"Package '{self.name}' must have a 'url' field.")

        for label, value in (("name", self.name), ("version", self.version)):
            if value.endswith(".") or not self._PATH_COMPONENT_RE.fullmatch(value):
                raise RecipeError(
                    f"Package '{self.name}': {label} '{value}' is not a safe "
                    f"path component. Use only letters, digits, '.', '_', '+' "
                    f"and '-', and do not end with '.'."
                )

        # A recipe with a checksum is a pin: a URL plus the digest of exactly
        # what should be at it. The digest is not required here -- a recipe is
        # also used to model packages that are never downloaded -- but a
        # checksum that is present has to be a real one. "sha256:placeholder"
        # parsed fine and then failed every single fetch with a mismatch, which
        # is how two shipped recipes stayed unfetchable. PackageFetcher.fetch()
        # separately refuses to download anything with no checksum at all.
        if self.checksum and not self._SHA256_RE.match(self.checksum):
            raise RecipeError(
                f"Package '{self.name}': checksum '{self.checksum}' is not a "
                f"sha256 digest. Expected 64 hex characters, optionally "
                f"prefixed with 'sha256:'. Placeholder values are rejected — "
                f"they turn every fetch of this package into a checksum "
                f"mismatch."
            )

        # Plaintext HTTP defeats the pin's purpose in the common case where a
        # recipe is edited without recomputing the digest, and it leaks what is
        # being built. Every shipped recipe already uses https.
        if self.url.startswith("http://"):
            raise RecipeError(
                f"Package '{self.name}': plaintext http:// is not accepted for "
                f"'{self.url}'. Use https://."
            )

        if self.build_system not in self.VALID_BUILD_SYSTEMS:
            raise RecipeError(
                f"Package '{self.name}': invalid build system '{self.build_system}'. "
                f"Must be one of {self.VALID_BUILD_SYSTEMS}."
            )

    def to_dict(self) -> Dict[str, Any]:
        """Convert recipe to dictionary for YAML serialization."""
        data: Dict[str, Any] = {
            "package": self.name,
            "version": self.version,
        }
        if self.description:
            data["description"] = self.description
        if self.license:
            data["license"] = self.license
        data["url"] = self.url
        if self.checksum:
            data["checksum"] = self.checksum
        data["build"] = self.build_system
        # Copies, not the live lists: a caller that appends to what it got
        # back must not edit the recipe behind its back. The key order is the
        # one index_sync's recipe_dict uses, with install_args after
        # build_args; parse_recipe() reads every key by name, so a dump and a
        # reload agree field for field regardless of order.
        if self.dependencies:
            data["dependencies"] = list(self.dependencies)
        if self.configure_args:
            data["configure_args"] = list(self.configure_args)
        if self.build_args:
            data["build_args"] = list(self.build_args)
        if self.install_args:
            data["install_args"] = list(self.install_args)
        if self.patches:
            data["patches"] = list(self.patches)
        return data


def _parse_string_list(
    raw: Dict[str, Any],
    field_name: str,
    fallback_field: Optional[str] = None,
) -> List[str]:
    """Parse a recipe field that must be a list of strings.

    Args:
        raw: Raw recipe mapping loaded from YAML.
        field_name: Preferred field name.
        fallback_field: Optional legacy/alternate field name used when the
            preferred field is absent.

    Returns:
        A copy of the validated list.

    Raises:
        RecipeError: If the field is not a list or contains non-string items.
    """
    if field_name in raw:
        value = raw[field_name]
    elif fallback_field is not None and fallback_field in raw:
        value = raw[fallback_field]
    else:
        value = []

    if not isinstance(value, list):
        raise RecipeError(f"'{field_name}' must be a list.")

    if not all(isinstance(item, str) for item in value):
        raise RecipeError(f"'{field_name}' must contain only strings.")

    return list(value)


def _parse_string(
    raw: Dict[str, Any],
    field_name: str,
    default: str = "",
    fallback_field: Optional[str] = None,
) -> str:
    """Parse a recipe field that must be a single string.

    An absent field and a blank one (YAML null) both give ``default``, as a
    null version or checksum already does. Any other non-string value is an
    invalid recipe: ``url: 123`` used to reach ``url.startswith()`` and
    ``package: 123`` the registry's name sort, and both raised something
    other than RecipeError, which aborted the whole registry scan.

    Raises:
        RecipeError: If the field holds a value that is not a string.
    """
    if field_name in raw:
        value = raw[field_name]
    elif fallback_field is not None and fallback_field in raw:
        value = raw[fallback_field]
    else:
        value = None

    if value is None:
        return default
    if not isinstance(value, str):
        raise RecipeError(f"'{field_name}' must be a string.")
    return value


def parse_recipe(
    raw: Dict[str, Any],
    source_path: Optional[Path] = None,
) -> PackageRecipe:
    """Parse a raw YAML dict into a PackageRecipe."""
    # A blank "version:" is YAML null; str(None) would be the truthy "None"
    # and slip past validate()'s missing-version check.
    raw_version = raw.get("version")
    # Same for a blank "checksum:", or a null one from a synced index entry:
    # it means no checksum, which the fetcher refuses to download. Passing
    # None through raised AttributeError in normalize_checksum(), which no
    # caller catches -- one such file broke every lookup in the registry.
    raw_checksum = raw.get("checksum")
    recipe = PackageRecipe(
        name=_parse_string(raw, "package", fallback_field="name"),
        version="" if raw_version is None else str(raw_version),
        url=_parse_string(raw, "url"),
        checksum="" if raw_checksum is None else str(raw_checksum),
        build_system=_parse_string(
            raw, "build", default="cmake", fallback_field="build_system"
        ),
        dependencies=_parse_string_list(
            raw,
            "dependencies",
            fallback_field="depends",
        ),
        patches=_parse_string_list(raw, "patches"),
        configure_args=_parse_string_list(raw, "configure_args"),
        build_args=_parse_string_list(raw, "build_args"),
        install_args=_parse_string_list(raw, "install_args"),
        description=_parse_string(raw, "description"),
        license=_parse_string(raw, "license"),
    )

    recipe.validate()
    return recipe


# Alias for backward compatibility
_parse_recipe = parse_recipe

_YAML_NUMBER_TAGS = ("tag:yaml.org,2002:int", "tag:yaml.org,2002:float")


def _safe_load_recipe(stream: Any) -> Any:
    """``yaml.safe_load()``, keeping an unquoted numeric version as written.

    YAML reads ``version: 1.10`` as the float 1.1 and ``version: 01`` as the
    int 1, so ``str()`` of the parsed value registered a different version
    than the recipe states -- and 1.10 then sorted below 1.9. Only the
    top-level ``version`` value is recovered from its source text; every
    other value parses exactly as ``safe_load`` parses it. A quoted or null
    version is not a number and is left to ``parse_recipe()``.

    Raises:
        yaml.YAMLError: If the stream is not valid YAML.
    """
    # The same steps safe_load() takes, keeping the node it constructs from.
    loader = yaml.SafeLoader(stream)
    try:
        node = loader.get_single_node()
        raw = None if node is None else loader.construct_document(node)
    finally:
        loader.dispose()

    if isinstance(raw, dict) and isinstance(node, yaml.MappingNode):
        # The last "version" pair is the one the dict holds: a later
        # duplicate key overrides an earlier one, and construction has
        # already moved any "<<" merged pairs ahead of the local ones. Only
        # that pair may be restored -- an earlier numeric duplicate must not
        # override a later string.
        version_nodes = [
            value_node
            for key_node, value_node in node.value
            if isinstance(key_node, yaml.ScalarNode)
            and key_node.value == "version"
        ]
        if (
            version_nodes
            and isinstance(version_nodes[-1], yaml.ScalarNode)
            and version_nodes[-1].tag in _YAML_NUMBER_TAGS
        ):
            raw["version"] = version_nodes[-1].value
    return raw


def load_recipe(recipe_path: str | Path) -> PackageRecipe:
    """Load a package recipe from a YAML file.

    Args:
        recipe_path: Path to the recipe YAML file.

    Returns:
        A validated PackageRecipe instance.

    Raises:
        RecipeError: If the recipe is invalid, including a file that is not
            YAML or not UTF-8.
        FileNotFoundError: If the file doesn't exist.
    """
    recipe_path = Path(recipe_path)

    if not recipe_path.exists():
        raise FileNotFoundError(f"Recipe file not found: {recipe_path}")

    # A file that does not parse is an invalid recipe like any other.
    # PackageRegistry.scan() skips RecipeError; a YAMLError or the
    # UnicodeDecodeError of a non-UTF-8 file escaped it instead, so one bad
    # file in any recipe directory -- the synced index cache included --
    # aborted the scan and took down package lookup for the whole project.
    try:
        with open(recipe_path, "r", encoding="utf-8") as f:
            raw = _safe_load_recipe(f)
    except (yaml.YAMLError, UnicodeDecodeError) as e:
        raise RecipeError(f"Recipe {recipe_path} is not valid YAML: {e}") from e

    if not isinstance(raw, dict):
        raise RecipeError(f"Invalid recipe format in {recipe_path}")

    return _parse_recipe(raw, recipe_path)


def load_recipe_from_string(content: str) -> PackageRecipe:
    """Load a package recipe from a YAML string."""
    try:
        raw = _safe_load_recipe(content)
    except yaml.YAMLError as e:
        raise RecipeError(f"Recipe is not valid YAML: {e}") from e

    if not isinstance(raw, dict):
        raise RecipeError("Invalid recipe format: expected a YAML mapping.")

    return _parse_recipe(raw)
