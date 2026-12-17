# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""`ebuild doctor` runs its probes at the same time, and reports as before.

Every check waits on a subprocess (`gcc --version`, `git rev-parse`). They
used to run one after another, so the report took the sum of all their
start-up times. These tests pin what must not change -- the checks, their
order and their contents -- and that the probes now overlap.
"""

import threading
import time
from types import SimpleNamespace

import pytest

import ebuild.deps
from ebuild.system import doctor as doc

_PROBE_SECONDS = 0.2


@pytest.fixture
def slow_tools(monkeypatch, tmp_path):
    """Every tool installed, both repos cloned, each probe taking a while."""
    for name in ("eos", "eboot"):
        (tmp_path / name / ".git").mkdir(parents=True)
    monkeypatch.setattr(ebuild.deps, "EBUILD_REPOS_DIR", tmp_path)
    monkeypatch.setattr(doc.shutil, "which", lambda n: "/opt/bin/" + n)

    state = {"running": 0, "peak": 0, "calls": 0}
    lock = threading.Lock()

    def fake_run(argv, **_kwargs):
        with lock:
            state["running"] += 1
            state["calls"] += 1
            state["peak"] = max(state["peak"], state["running"])
        time.sleep(_PROBE_SECONDS)
        with lock:
            state["running"] -= 1
        if argv[0] == "git":
            return SimpleNamespace(stdout="main\n", stderr="", returncode=0)
        return SimpleNamespace(stdout=f"{argv[0]} 1.2.3\n", stderr="",
                               returncode=0)

    monkeypatch.setattr(doc.subprocess, "run", fake_run)
    return state, tmp_path


def test_the_report_is_the_same_checks_in_the_same_order(slow_tools):
    _, repos = slow_tools
    checks = doc.run_all()

    assert [c.name for c in checks] == [
        "python", "ninja", "cmake", "host compiler", "size", "git",
        "aarch64-linux-gnu", "arm-none-eabi", "xtensa-esp32-elf",
        "eos repo", "eboot repo",
    ]
    assert checks[1].detail == "1.2.3 (/opt/bin/ninja)"
    assert checks[7].detail == "1.2.3 (/opt/bin/arm-none-eabi-gcc)"
    assert checks[9].detail == f"{repos / 'eos'} (main)"
    assert checks[10].detail == f"{repos / 'eboot'} (main)"
    assert all(c.status == doc.OK for c in checks)


def test_the_groups_report_as_the_serial_composition(slow_tools):
    assert doc.run_all() == (
        doc.host_checks() + doc.toolchain_checks() + doc.repo_checks()
    )


def test_probes_overlap(slow_tools):
    state, _ = slow_tools
    start = time.perf_counter()
    doc.run_all()
    elapsed = time.perf_counter() - start

    # 5 host + 3 toolchain + 2 repo probes.
    assert state["calls"] == 10
    assert state["peak"] > 1
    # Run one after another they take 10 probe times; the host group alone
    # is 5, and the other groups now run beside it.
    assert elapsed < 8 * _PROBE_SECONDS


def test_missing_repos_and_toolchains_keep_their_order(monkeypatch, tmp_path):
    monkeypatch.setattr(ebuild.deps, "EBUILD_REPOS_DIR", tmp_path)
    monkeypatch.setattr(doc.shutil, "which", lambda _n: None)

    toolchains = doc.toolchain_checks()
    repos = doc.repo_checks()

    assert [c.name for c in toolchains] == sorted(doc._CROSS_TOOLCHAINS)
    assert all(c.status == doc.WARN for c in toolchains)
    assert [(c.name, c.status) for c in repos] == [
        ("eos repo", doc.MISSING), ("eboot repo", doc.MISSING)]


def test_an_exception_in_a_probe_still_propagates(monkeypatch, tmp_path):
    monkeypatch.setattr(ebuild.deps, "EBUILD_REPOS_DIR", tmp_path)
    monkeypatch.setattr(doc.shutil, "which", lambda n: "/opt/bin/" + n)

    def boom(*_a, **_k):
        raise RuntimeError("probe exploded")

    monkeypatch.setattr(doc, "_version_of", boom)
    with pytest.raises(RuntimeError, match="probe exploded"):
        doc.toolchain_checks()


def test_a_probe_that_cannot_start_reports_no_version(monkeypatch):
    monkeypatch.setattr(doc.shutil, "which", lambda n: "/opt/bin/" + n)

    def missing(*_a, **_k):
        raise OSError("gone")

    monkeypatch.setattr(doc.subprocess, "run", missing)
    assert all(c.detail == f"(/opt/bin/{c.name}-gcc)"
               for c in doc.toolchain_checks())
