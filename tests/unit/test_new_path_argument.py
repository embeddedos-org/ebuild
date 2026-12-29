"""`ebuild new` given a path, such as ``ebuild new ~/work/blink``.

The shell expands ``~`` to an absolute path. The command used to crash
with ValueError after writing the first file, leaving a half-made project
that a re-run then refused as "Directory already exists".
"""
from pathlib import Path

import yaml
from click.testing import CliRunner

from ebuild.cli.commands import cli


def test_new_accepts_an_absolute_project_path(tmp_path: Path) -> None:
    project = tmp_path / "work" / "blink"

    result = CliRunner().invoke(cli, ["new", str(project)])

    assert result.exit_code == 0, (result.output, result.exception)
    for name in ("src/main.c", "build.yaml", "eos.yaml", "README.md",
                 "tests/test_main.c"):
        assert (project / name).is_file(), name


def test_project_is_named_after_the_last_path_component(tmp_path: Path) -> None:
    project = tmp_path / "work" / "blink"

    result = CliRunner().invoke(cli, ["new", str(project)])

    assert result.exit_code == 0, (result.output, result.exception)
    config = yaml.safe_load((project / "build.yaml").read_text(encoding="utf-8"))
    assert config["project"]["name"] == "blink"
    assert [t["name"] for t in config["targets"]] == ["blink", "test_blink"]


def test_plain_name_output_is_unchanged(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(cli, ["new", "proj"])

    assert result.exit_code == 0, (result.output, result.exception)
    assert str(Path("proj") / "build.yaml") in result.output
