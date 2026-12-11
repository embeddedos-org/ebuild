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
from ebuild.core.scheduler import REPORTING_FAILED_NOTE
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


class _UnprintableFor(Logger):
    """A strict replacement stderr that cannot encode one package's em dash.

    Python's own stderr escapes such characters, so this needs a replaced
    stream (an embedding host, a wrapper); see _log_error_safely.
    """

    def __init__(self, name):
        super().__init__()
        self.name = name

    def error(self, msg):
        if f"{self.name} — failed" in msg:
            raise UnicodeEncodeError("ascii", msg, 0, 1, "ordinal not in range(128)")
        super().error(msg)


def test_unencodable_failure_line_is_printed_as_ascii(tmp_path, monkeypatch, capsys):
    """run_graph swallows errors from its reporting callbacks, so a line the
    stream could not encode used to vanish while the summary pointed at it."""
    exc = FetchError("DETAIL-XYZ")
    cfg = _cfg_failing_fetch(tmp_path, monkeypatch, exc)

    with pytest.raises(PackagesFailedError, match=r"^demo failed \(see the error above\)\.$"):
        commands._install_packages(cfg, tmp_path / "build", _UnprintableFor("demo"))

    captured = capsys.readouterr()
    text = captured.out + captured.err
    assert "demo \\u2014 failed: DETAIL-XYZ" in text
    assert text.count("DETAIL-XYZ") == 1


def test_fetch_failure_is_summarised_and_printed_once(tmp_path, monkeypatch, capsys):
    """Review finding: no test exercised the FetchError half of the summary."""
    exc = FetchError("Checksum mismatch for demo-1.0.tar.gz")
    cfg = _cfg_failing_fetch(tmp_path, monkeypatch, exc)

    with pytest.raises(PackagesFailedError, match=r"^demo failed \(see the error above\)\.$"):
        commands._install_packages(cfg, tmp_path / "build", Logger())

    captured = capsys.readouterr()
    assert (captured.out + captured.err).count("Checksum mismatch") == 1


def test_keyboard_interrupt_prints_no_failed_line(tmp_path, monkeypatch, capsys):
    cfg = _cfg_failing_fetch(tmp_path, monkeypatch, KeyboardInterrupt())

    with pytest.raises(KeyboardInterrupt):
        commands._install_packages(cfg, tmp_path / "build", Logger())

    captured = capsys.readouterr()
    assert "— failed" not in captured.out + captured.err


def test_keyboard_interrupt_does_not_report_dependents_as_skipped(tmp_path, monkeypatch, capsys):
    """Review finding: Ctrl-C in a sequential run printed "app — skipped (a
    dependency failed)", although no dependency failed."""
    src = _project(tmp_path / "proj", "app", "base", depends={"app": ["base"]})
    cfg = SimpleNamespace(packages=[SimpleNamespace(name="app", version="1.0")], source_dir=src)

    def fetch(self, recipe, extract_to):
        raise KeyboardInterrupt

    monkeypatch.setattr(commands.PackageFetcher, "fetch", fetch)

    with pytest.raises(KeyboardInterrupt):
        commands._install_packages(cfg, tmp_path / "build", Logger())

    captured = capsys.readouterr()
    assert "skipped" not in captured.out + captured.err


def test_mixed_failures_with_the_real_scheduler_surface_the_unexpected_error(
    tmp_path, monkeypatch
):
    """One package's BuildError and another's KeyError, in a real parallel
    run: whichever finished first, the KeyError is what reaches the caller."""
    key_err = KeyError("K-DETAIL")

    def fetch(self, recipe, extract_to):
        raise key_err if recipe.name == "beta" else BuildError("B-DETAIL")

    monkeypatch.setattr(commands.PackageFetcher, "fetch", fetch)

    with pytest.raises(KeyError) as excinfo:
        commands._install_packages(_cfg_two(tmp_path), tmp_path / "build", Logger(), jobs=2)

    assert excinfo.value is key_err


# ── which exception run_graph re-raises is a race ──────────────────────
#
# In a parallel run, run_graph re-raises whichever task failed first. Every
# other part of its failure path is fixed: once all running tasks finish it
# calls on_failure for each failed node in graph order (scheduler.py, "In
# graph order"), swallowing any error a callback raises, then re-raises.
# This stand-in reproduces that, with the re-raised failure chosen by the
# test so both outcomes of the race are exercised.


def _scheduler_reraising(failures, reraise):
    """*failures*: (name, exc) in graph order; *reraise*: the race's winner."""

    def fake_run_graph(graph, task, jobs=1, on_skip=None, on_failure=None):
        for name, exc in failures:
            try:
                on_failure(name, exc)
            except Exception:
                pass  # run_graph's _report swallows callback errors
        raise dict(failures)[reraise]

    return fake_run_graph


def _cfg_two(tmp_path):
    src = _project(tmp_path / "proj", "alpha", "beta")
    return SimpleNamespace(
        packages=[SimpleNamespace(name=n, version="1.0") for n in ("alpha", "beta")],
        source_dir=src,
    )


@pytest.mark.parametrize("reraised", ["alpha", "beta"])
def test_mixed_failures_always_surface_the_unexpected_error(tmp_path, monkeypatch, capsys, reraised):
    """Review finding: with one BuildError and one KeyError, the result was a
    summary hiding the KeyError or the raw KeyError, depending on timing."""
    build_err, key_err = BuildError("B-DETAIL"), KeyError("K-DETAIL")
    failures = [("alpha", build_err), ("beta", key_err)]
    monkeypatch.setattr(commands, "run_graph", _scheduler_reraising(failures, reraised))

    with pytest.raises(KeyError) as excinfo:
        commands._install_packages(_cfg_two(tmp_path), tmp_path / "build", Logger())

    assert excinfo.value is key_err
    captured = capsys.readouterr()
    assert (captured.out + captured.err).count("B-DETAIL") == 1


@pytest.mark.parametrize("reraised", ["alpha", "beta"])
def test_first_unexpected_error_in_report_order_wins_with_its_own_chain(
    tmp_path, monkeypatch, reraised
):
    """Review findings: raising one failure while handling another chained
    them falsely ("During handling of ..."); the fix for that, `from None`,
    then erased the task's own cause, but only when the other task won the
    race. Either way round, the error must keep exactly its own chain."""
    root = OSError("ROOT")
    try:
        try:
            raise root
        except OSError as e:
            raise KeyError("alpha-bug") from e
    except KeyError as e:
        first = e
    second = RuntimeError("beta-bug")
    failures = [("alpha", first), ("beta", second)]
    monkeypatch.setattr(commands, "run_graph", _scheduler_reraising(failures, reraised))

    with pytest.raises(KeyError) as excinfo:
        commands._install_packages(_cfg_two(tmp_path), tmp_path / "build", Logger())

    assert excinfo.value is first
    assert excinfo.value.__cause__ is root
    assert excinfo.value.__context__ is root
    assert excinfo.value.__context__ is not second


@pytest.mark.parametrize("reraised", ["alpha", "beta"])
def test_unencodable_line_is_not_lost_when_another_error_is_raised(
    tmp_path, monkeypatch, capsys, reraised
):
    """Review finding: alpha's line could not be printed and beta's KeyError
    was raised, so ALPHA-DETAIL appeared nowhere."""
    failures = [("alpha", BuildError("ALPHA-DETAIL")), ("beta", KeyError("K"))]
    monkeypatch.setattr(commands, "run_graph", _scheduler_reraising(failures, reraised))

    with pytest.raises(KeyError):
        commands._install_packages(_cfg_two(tmp_path), tmp_path / "build", _UnprintableFor("alpha"))

    captured = capsys.readouterr()
    assert (captured.out + captured.err).count("ALPHA-DETAIL") == 1


@pytest.mark.parametrize("reraised", ["alpha", "beta"])
def test_unencodable_line_in_a_parallel_run_is_never_lost(tmp_path, monkeypatch, capsys, reraised):
    """Earlier finding: alpha's line failed to print and beta's error was the
    one re-raised, so alpha was neither named nor shown."""
    failures = [("alpha", BuildError("ALPHA-DETAIL")), ("beta", BuildError("BETA-DETAIL"))]
    monkeypatch.setattr(commands, "run_graph", _scheduler_reraising(failures, reraised))

    with pytest.raises(PackagesFailedError) as excinfo:
        commands._install_packages(_cfg_two(tmp_path), tmp_path / "build", _UnprintableFor("alpha"))

    assert excinfo.value.names == ["alpha", "beta"]
    captured = capsys.readouterr()
    text = captured.out + captured.err
    assert text.count("ALPHA-DETAIL") == 1
    assert text.count("BETA-DETAIL") == 1


@pytest.mark.parametrize("reraised", ["alpha", "beta"])
def test_task_interrupt_in_a_parallel_run_always_propagates(tmp_path, monkeypatch, capsys, reraised):
    """Review finding: a task's SystemExit was dropped when another task's
    BuildError was the one re-raised; the run then ended in a summary.

    This is a task raising SystemExit/KeyboardInterrupt itself. A real
    Ctrl-C in a parallel run reaches only the main thread, which leaves
    run_graph without reporting anything and passes through unchanged."""
    stop = SystemExit(3)
    failures = [("alpha", stop), ("beta", BuildError("BETA-DETAIL"))]
    monkeypatch.setattr(commands, "run_graph", _scheduler_reraising(failures, reraised))

    with pytest.raises(SystemExit) as excinfo:
        commands._install_packages(_cfg_two(tmp_path), tmp_path / "build", Logger())

    assert excinfo.value is stop
    captured = capsys.readouterr()
    text = captured.out + captured.err
    assert "alpha — failed" not in text
    assert text.count("BETA-DETAIL") == 1


@pytest.mark.parametrize("reraised", ["alpha", "beta"])
def test_task_interrupt_wins_over_an_earlier_unexpected_error(tmp_path, monkeypatch, reraised):
    """A task's KeyboardInterrupt (e.g. Ctrl-C in a sequential run, where
    tasks run on the main thread) must stop the run as itself, even when a
    package earlier in graph order failed with some other error."""
    stop = KeyboardInterrupt()
    failures = [("alpha", KeyError("alpha-bug")), ("beta", stop)]
    monkeypatch.setattr(commands, "run_graph", _scheduler_reraising(failures, reraised))

    with pytest.raises(KeyboardInterrupt) as excinfo:
        commands._install_packages(_cfg_two(tmp_path), tmp_path / "build", Logger())

    assert excinfo.value is stop


def _scheduler_with_skips(failures, reraise, skipped, problems=()):
    """Like _scheduler_reraising, then reports *skipped* nodes through
    on_skip with the re-raised failure as cause (scheduler.py does both),
    and attaches *problems* as a note the way _attach_problems does."""

    def fake_run_graph(graph, task, jobs=1, on_skip=None, on_failure=None):
        winner = dict(failures)[reraise]
        for name, exc in failures:
            try:
                on_failure(name, exc)
            except Exception:
                pass
        for name in skipped:
            on_skip(name, winner)
        for note in problems:
            winner.add_note(note)
        raise winner

    return fake_run_graph


def _cfg_three(tmp_path):
    src = _project(tmp_path / "proj", "alpha", "beta", "gamma", depends={"gamma": ["beta"]})
    return SimpleNamespace(
        packages=[SimpleNamespace(name=n, version="1.0") for n in ("alpha", "gamma")],
        source_dir=src,
    )


@pytest.mark.parametrize("reraised", ["alpha", "beta"])
def test_skips_are_reported_whichever_failure_won_the_race(tmp_path, monkeypatch, capsys, reraised):
    """Review finding: run_graph passes the *first* failure as every skip's
    cause, so a worker's SystemExit winning the race hid gamma's skip, even
    though gamma's own dependency (beta) hit a BuildError."""
    failures = [("alpha", SystemExit(3)), ("beta", BuildError("BETA-DETAIL"))]
    monkeypatch.setattr(
        commands, "run_graph", _scheduler_with_skips(failures, reraised, ["gamma"])
    )

    with pytest.raises(SystemExit):
        commands._install_packages(_cfg_three(tmp_path), tmp_path / "build", Logger())

    captured = capsys.readouterr()
    assert "gamma — skipped (a dependency failed)" in captured.out + captured.err


def test_summary_names_failures_in_graph_order(tmp_path, monkeypatch):
    """Review finding: sorting the names survived, as every fixture's graph
    order was alphabetical. Here run_graph reports beta first."""
    failures = [("beta", BuildError("B")), ("alpha", BuildError("A"))]
    monkeypatch.setattr(commands, "run_graph", _scheduler_reraising(failures, "alpha"))

    with pytest.raises(PackagesFailedError) as excinfo:
        commands._install_packages(_cfg_two(tmp_path), tmp_path / "build", Logger())

    assert excinfo.value.names == ["beta", "alpha"]


_NOTES_3_11 = pytest.mark.skipif(
    not hasattr(BaseException, "add_note"), reason="exception notes are 3.11+"
)


@_NOTES_3_11
@pytest.mark.parametrize("reraised", ["alpha", "beta"])
def test_scheduler_notes_survive_whichever_exception_is_raised(tmp_path, monkeypatch, reraised):
    """Review findings: notes run_graph attaches to the exception it re-raises
    were dropped when a different failure was raised to the caller; and only
    run_graph's own note may move, not notes that belong to that exception."""
    alpha_err, beta_err = KeyError("alpha-bug"), BuildError("B")
    beta_err.add_note("beta's own note")
    failures = [("alpha", alpha_err), ("beta", beta_err)]
    note = REPORTING_FAILED_NOTE + "x: OSError: boom"
    monkeypatch.setattr(
        commands, "run_graph", _scheduler_with_skips(failures, reraised, [], [note])
    )

    with pytest.raises(KeyError) as excinfo:
        commands._install_packages(_cfg_two(tmp_path), tmp_path / "build", Logger())

    assert excinfo.value is alpha_err
    assert excinfo.value.__notes__.count(note) == 1
    assert "beta's own note" not in excinfo.value.__notes__


@_NOTES_3_11
def test_scheduler_note_reaches_the_summary_but_the_failures_own_notes_do_not(
    tmp_path, monkeypatch
):
    beta_err = BuildError("B")
    beta_err.add_note("beta's own note")
    failures = [("alpha", BuildError("A")), ("beta", beta_err)]
    note = REPORTING_FAILED_NOTE + "x: OSError: boom"
    monkeypatch.setattr(commands, "run_graph", _scheduler_with_skips(failures, "beta", [], [note]))

    with pytest.raises(PackagesFailedError) as excinfo:
        commands._install_packages(_cfg_two(tmp_path), tmp_path / "build", Logger())

    assert excinfo.value.__notes__ == [note]
    assert excinfo.value.__cause__ is beta_err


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
