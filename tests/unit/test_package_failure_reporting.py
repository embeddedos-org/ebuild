# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A failed package's error is printed once, followed by a one-line summary.

``_install_packages`` reports every failed package through the scheduler's
``on_failure`` callback, because a parallel build can re-raise only one of
its exceptions. The command handlers then printed the re-raised exception
again, so the first failure always appeared twice:

    [error]   demo — failed: Package build failed at step 'cmake configure' ...
    [error] Package error: Package build failed at step 'cmake configure' ...

Only the network fetch and the build tool's exit status are faked here; the
recipes, resolver, scheduler, PackageBuilder and CLI handlers are real.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from click.testing import CliRunner

import ebuild.packages.builder as builder_mod
from ebuild.cli import commands
from ebuild.cli.commands import PackagesFailedError, cli
from ebuild.cli.logger import Logger
from ebuild.core.graph import CycleError
from ebuild.packages.builder import BuildError
from ebuild.packages.fetcher import FetchError

STEP_DETAIL = "Package build failed at step 'cmake configure'"


def _project(root: Path, *names: str, depends: dict | None = None) -> Path:
    (root / "recipes").mkdir(parents=True)
    for name in names:
        deps = (depends or {}).get(name, [])
        (root / "recipes" / f"{name}.yaml").write_text(
            f"package: {name}\n"
            f"version: '1.0'\n"
            f"url: https://example.invalid/{name}-1.0.tar.gz\n"
            f"checksum: sha256:{'a' * 64}\n"
            f"build: cmake\n"
            f"dependencies: {deps!r}\n",
            encoding="utf-8",
        )
    packages = "".join(f"  - name: {n}\n    version: '1.0'\n" for n in names)
    (root / "build.yaml").write_text(
        "project:\n  name: probe\n  version: '0.1.0'\n"
        f"packages:\n{packages}"
        "targets:\n  - name: app\n    type: executable\n    sources: [main.c]\n",
        encoding="utf-8",
    )
    return root


@pytest.fixture
def failing_builds(monkeypatch):
    """No network; every build tool invocation exits 1."""

    def fake_fetch(self, recipe, extract_to):
        Path(extract_to).mkdir(parents=True, exist_ok=True)
        return Path(extract_to)

    monkeypatch.setattr(commands.PackageFetcher, "fetch", fake_fetch)
    monkeypatch.setattr(
        builder_mod.subprocess, "run", lambda cmd, **kw: SimpleNamespace(returncode=1)
    )


def _output(result) -> str:
    """stdout + stderr, each exactly once.

    Click 8.2+ includes stderr in ``result.output`` and offers ``stdout`` /
    ``stderr`` separately; older Click mixes them into ``output`` and raises
    ValueError on ``stderr``. Counting lines needs neither stream twice.
    """
    try:
        return (result.stdout or "") + (result.stderr or "")
    except ValueError:
        return result.output or ""


@pytest.mark.parametrize(
    "command, prefix",
    [("install", "Package error: "), ("build", "Package error: "), ("configure", "Error: ")],
)
def test_command_prints_the_failure_once_then_a_summary(
    tmp_path, failing_builds, monkeypatch, command, prefix
):
    project = _project(tmp_path / "proj", "demo")
    (project / "main.c").write_text("int main(void) { return 0; }\n", encoding="utf-8")
    monkeypatch.chdir(project)

    result = CliRunner().invoke(cli, [command])

    out = _output(result)
    assert result.exit_code == 1, out
    assert out.count(STEP_DETAIL) == 1, out
    assert "demo — failed: " + STEP_DETAIL in out
    assert prefix + "demo failed (see the error above)." in out


def test_parallel_failures_are_each_printed_once_and_all_named(tmp_path, failing_builds, capsys):
    src = _project(tmp_path / "proj", "alpha", "beta")
    cfg = SimpleNamespace(
        packages=[SimpleNamespace(name=n, version="1.0") for n in ("alpha", "beta")],
        source_dir=src,
    )

    with pytest.raises(PackagesFailedError) as excinfo:
        commands._install_packages(cfg, tmp_path / "build", Logger(), jobs=2)

    assert sorted(excinfo.value.names) == ["alpha", "beta"]
    assert str(excinfo.value).startswith("2 packages failed: ")
    assert str(excinfo.value).endswith("(see the errors above).")
    # The detail is kept for anyone who needs it, chained as the cause.
    assert isinstance(excinfo.value.__cause__, BuildError)
    assert not isinstance(excinfo.value.__cause__, PackagesFailedError)

    captured = capsys.readouterr()
    text = captured.out + captured.err
    assert text.count(STEP_DETAIL) == 2, text
    assert "alpha — failed: " in text and "beta — failed: " in text


def test_skipped_dependent_is_not_named_as_failed(tmp_path, failing_builds, capsys):
    src = _project(tmp_path / "proj", "app", "base", depends={"app": ["base"]})
    cfg = SimpleNamespace(
        packages=[SimpleNamespace(name="app", version="1.0")], source_dir=src
    )

    with pytest.raises(PackagesFailedError) as excinfo:
        commands._install_packages(cfg, tmp_path / "build", Logger())

    assert excinfo.value.names == ["base"]
    captured = capsys.readouterr()
    text = captured.out + captured.err
    assert "app — skipped (a dependency failed)" in text
    assert text.count(STEP_DETAIL) == 1, text


def _cfg_failing_fetch(tmp_path, monkeypatch, exc):
    src = _project(tmp_path / "proj", "demo")

    def fetch(self, recipe, extract_to):
        raise exc

    monkeypatch.setattr(commands.PackageFetcher, "fetch", fetch)
    return SimpleNamespace(packages=[SimpleNamespace(name="demo", version="1.0")], source_dir=src)


@pytest.mark.parametrize(
    "exc",
    [KeyError("demo"), FileNotFoundError(2, "No such file or directory", "git"), RuntimeError("x")],
    ids=["KeyError", "FileNotFoundError", "RuntimeError"],
)
def test_non_package_errors_pass_through_unchanged(tmp_path, monkeypatch, exc):
    """Review finding: wrapping every exception hid a bug's KeyError behind
    "package failed" and bypassed the FileNotFoundError and RuntimeError
    handlers that name a missing tool or print the message."""
    cfg = _cfg_failing_fetch(tmp_path, monkeypatch, exc)

    with pytest.raises(type(exc)) as excinfo:
        commands._install_packages(cfg, tmp_path / "build", Logger())

    assert excinfo.value is exc


def test_error_reaches_caller_intact_when_its_line_could_not_be_printed(tmp_path, monkeypatch):
    """Review finding: if printing the per-package line fails, the summary
    "see the error above" would point at nothing and the detail was lost."""
    exc = FetchError("DETAIL-XYZ")
    cfg = _cfg_failing_fetch(tmp_path, monkeypatch, exc)

    class UnprintableErrors(Logger):
        def error(self, msg):
            if "— failed" in msg:
                raise UnicodeEncodeError("cp1252", msg, 0, 1, "cannot encode")
            super().error(msg)

    with pytest.raises(FetchError) as excinfo:
        commands._install_packages(cfg, tmp_path / "build", UnprintableErrors())

    assert excinfo.value is exc


def test_summary_is_a_build_error_so_existing_handlers_still_catch_it():
    assert issubclass(PackagesFailedError, BuildError)
    assert str(PackagesFailedError(["zlib"])) == "zlib failed (see the error above)."


def test_error_raised_before_any_package_ran_passes_through_unchanged(tmp_path, monkeypatch):
    """A scheduler error is not a package failure: nothing printed it yet."""
    src = _project(tmp_path / "proj", "demo")
    cfg = SimpleNamespace(packages=[SimpleNamespace(name="demo", version="1.0")], source_dir=src)

    def cyclic(*args, **kwargs):
        raise CycleError("Dependency cycle detected: a -> b -> a")

    monkeypatch.setattr(commands, "run_graph", cyclic)

    with pytest.raises(CycleError, match="a -> b -> a"):
        commands._install_packages(cfg, tmp_path / "build", Logger())
