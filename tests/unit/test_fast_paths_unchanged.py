# SPDX-License-Identifier: MIT
"""The start-up and YAML fast paths must not change what users see.

libyaml (``yaml.CSafeLoader``) accepts some documents the pure-Python
loader rejects, and words its errors differently. ebuild uses it only where
the two agree, so configs and recipes that failed before still fail, with
the same message. The CLI must not import importlib.metadata at start-up,
yet --version must print what it always printed.
"""

import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner

import ebuild
from ebuild.cli.commands import cli
from ebuild.core.config import ConfigError, load_config
from ebuild.packages.recipe import RecipeError, load_recipe, load_recipe_from_string

REPO_ROOT = Path(__file__).resolve().parents[2]

# Each is rejected by the pure-Python loader but accepted by libyaml.
LIBYAML_ONLY = {
    "tab in plain scalar": "project:\n  name: mips3\t2r2\n",
    "question mark in flow mapping": "project: {name? : demo}\n",
    "question mark in flow sequence": "project:\n  tags: [us? b]\n",
    "comment against block scalar header": "project:\n  name: |#note\n    demo\n",
}


@pytest.mark.parametrize("text", LIBYAML_ONLY.values(), ids=LIBYAML_ONLY.keys())
def test_config_libyaml_would_accept_is_still_rejected(tmp_path, text):
    path = tmp_path / "build.yaml"
    path.write_text(text, encoding="utf-8")

    with pytest.raises(ConfigError, match="line"):
        load_config(path)


@pytest.mark.parametrize("text", LIBYAML_ONLY.values(), ids=LIBYAML_ONLY.keys())
def test_recipe_libyaml_would_accept_is_still_rejected(text):
    with pytest.raises(RecipeError, match="not valid YAML"):
        load_recipe_from_string(text.replace("project", "package"))


@pytest.mark.parametrize("text", [
    "package: zlib\nversion: 1.3\nurl: [unclosed\n",      # plain ASCII
    "package: zlib\nversion: 1.3\n\turl: x\n",            # tab
    "package: zlib\nversion: 1.3\ndescription: café: x: y\n",  # non-ASCII
])
def test_recipe_yaml_error_reads_as_pure_python_loader(tmp_path, text):
    """The message, file name and position come from the pure-Python loader."""
    path = tmp_path / "zlib.yaml"
    path.write_text(text, encoding="utf-8")
    with open(path, "r", encoding="utf-8") as f:
        with pytest.raises(yaml.YAMLError) as expected:
            yaml.safe_load(f)

    with pytest.raises(RecipeError) as raised:
        load_recipe(path)

    assert str(raised.value) == f"Recipe {path} is not valid YAML: {expected.value}"


def test_recipe_not_utf8_reads_as_before(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_bytes(b"package: x\nversion: 1\n" + b"a" * 70000 + b"\xff\n")
    with open(path, "r", encoding="utf-8") as f:
        with pytest.raises(UnicodeDecodeError) as expected:
            yaml.safe_load(f)

    with pytest.raises(RecipeError) as raised:
        load_recipe(path)

    assert str(raised.value) == f"Recipe {path} is not valid YAML: {expected.value}"


def test_recipe_fast_path_keeps_numeric_version_text(tmp_path):
    """The node the version is recovered from must still be the YAML node."""
    path = tmp_path / "zlib.yaml"
    path.write_text(
        "package: zlib\nversion: 1.10\nurl: https://example.invalid/z.tgz\n"
        "build: cmake\n",
        encoding="utf-8",
    )

    assert load_recipe(path).version == "1.10"


def test_cli_import_does_not_load_package_metadata():
    """importlib.metadata cost a third of every command's start-up."""
    probe = "import sys, ebuild.cli.commands; print('importlib.metadata' in sys.modules)"
    result = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=REPO_ROOT, capture_output=True, text=True, check=True,
    )

    assert result.stdout.strip() == "False"


def test_cli_version_output_unchanged():
    result = CliRunner().invoke(cli, ["--version"])

    assert result.exit_code == 0
    assert result.output == f"ebuild, version {ebuild.__version__}\n"
    assert ebuild.__version__ != ""


def test_package_version_attribute_still_available():
    from ebuild.cli import __version__ as cli_version

    assert cli_version == ebuild.__version__
    with pytest.raises(AttributeError):
        ebuild.no_such_attribute
