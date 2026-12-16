# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""What ``integration`` and ``qemu`` build from each repo, and what they report."""

from pathlib import Path

import pytest
from click.testing import CliRunner

from ebuild.cli import integration
from ebuild.cli.commands import cli

REPOS = {name: Path(name) for name in ("eos", "eni", "eipc")}


@pytest.fixture
def builds(monkeypatch):
    """Record each CMake build. eni fails when its name is in ``failing``."""
    calls = []
    failing = set()

    def fake_build(repo_dir, build_dir, extra_flags, log, subdir=None):
        calls.append((repo_dir.name, extra_flags, subdir))
        return repo_dir.name not in failing

    def stop(*_args):
        raise SystemExit(7)

    monkeypatch.setattr(integration, "_find_repos", lambda _workspace: dict(REPOS))
    monkeypatch.setattr(integration, "_cmake_build", fake_build)
    # Everything after the builds is outside these tests.
    monkeypatch.setattr(integration, "_build_rootfs", stop)
    return calls, failing


@pytest.fixture
def messages(monkeypatch):
    """What is logged, in order. stdout and stderr lose their relative order."""
    logged = []
    for level in ("step", "info", "success", "warning"):
        monkeypatch.setattr(
            integration.Logger, level,
            lambda _self, text, level=level: logged.append((level, text.strip())))
    return logged


def run(tmp_path, command, *args):
    result = CliRunner().invoke(cli, [
        command, "--workspace", str(tmp_path), "--build-dir", str(tmp_path / "out"), *args])
    assert result.exit_code == 7, (result.output, result.exception)


def build_messages(logged):
    """The messages from the first build to the total."""
    first = next(i for i, (_, text) in enumerate(logged) if text.startswith("Building"))
    last = next(i for i, (_, text) in enumerate(logged) if text.startswith("Built"))
    return logged[first:last + 1]


@pytest.mark.parametrize("command", ["integration", "qemu"])
def test_each_repo_is_built_with_its_own_flags(tmp_path, builds, command):
    run(tmp_path, command)
    assert builds[0] == [
        ("eos", "-DEOS_BUILD_TESTS=OFF", None),
        ("eni", "-DENI_BUILD_TESTS=OFF", None),
        ("eipc", "", "sdk/c"),
    ]


def test_with_tests_turns_the_flags_on(tmp_path, builds):
    run(tmp_path, "integration", "--with-tests")
    assert [flags for _name, flags, _subdir in builds[0]] == [
        "-DEOS_BUILD_TESTS=ON", "-DENI_BUILD_TESTS=ON", ""]


def test_integration_reports_every_outcome(tmp_path, builds, messages):
    builds[1].update({"eni", "eipc"})
    run(tmp_path, "integration")
    assert build_messages(messages) == [
        ("step", "Building eos..."), ("success", "eos \u2713"),
        ("step", "Building eni..."), ("warning", "eni \u2014 build failed, continuing"),
        ("step", "Building eipc C SDK..."), ("warning", "eipc C SDK \u2014 skipped"),
        ("info", "Built 1/3 packages"),
    ]


def test_successful_sdk_build_is_reported(tmp_path, builds, messages):
    run(tmp_path, "integration")
    assert ("success", "eipc C SDK \u2713") in messages
    assert ("info", "Built 3/3 packages") in messages


def test_qemu_reports_only_the_total(tmp_path, builds, messages):
    builds[1].add("eni")
    run(tmp_path, "qemu")
    assert build_messages(messages) == [
        ("step", "Building eos..."), ("step", "Building eni..."),
        ("step", "Building eipc C SDK..."),
        ("info", "Built 2 packages, 0 libraries"),
    ]
