# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests for ebuild.plugins — entry-point discovery and lifecycle hooks.

The boundary mocked here is ``importlib.metadata.entry_points``: that is what
installed packages populate, and these tests must not depend on which
packages happen to be installed. Everything inside ebuild runs for real.
"""

from __future__ import annotations

import logging

import click
import pytest
from click.testing import CliRunner

import ebuild.plugins as plugins
from ebuild.plugins.base import BuildContext, BuildResult, PluginBase


class _EntryPoint:
    def __init__(self, name, target):
        self.name = name
        self._target = target

    def load(self):
        if isinstance(self._target, BaseException):
            raise self._target
        return self._target


class _EntryPoints(list):
    """Modern (3.10+) shape: has ``select(group=...)``."""

    def __init__(self, groups):
        super().__init__()
        self._groups = groups

    def select(self, group):
        return self._groups.get(group, [])


class _Recorder(PluginBase):
    name = "recorder"
    version = "1.2.3"

    def __init__(self):
        self.calls = []

    def on_pre_build(self, context):
        self.calls.append(("pre", context))

    def on_post_build(self, context, result):
        self.calls.append(("post", context, result))

    def on_package_resolve(self, package_name, version):
        self.calls.append(("resolve", package_name, version))

    def on_hardware_analyze(self, profile):
        self.calls.append(("hw", profile))

    def register_commands(self, cli):
        @cli.command("recorder-hello")
        def _hello():
            click.echo("hello from plugin")


class _Exploding(PluginBase):
    name = "exploding"

    def on_pre_build(self, context):
        raise RuntimeError("boom-pre")

    def on_post_build(self, context, result):
        raise RuntimeError("boom-post")

    def on_package_resolve(self, package_name, version):
        raise RuntimeError("boom-resolve")

    def on_hardware_analyze(self, profile):
        raise RuntimeError("boom-hw")

    def register_commands(self, cli):
        raise RuntimeError("boom-cmd")


class _NotAPlugin:
    pass


@pytest.fixture(autouse=True)
def _isolated_registry(monkeypatch):
    """discover_plugins() caches into a module global; reset it per test."""
    monkeypatch.setattr(plugins, "_loaded_plugins", [])


def _install(monkeypatch, entry_points):
    calls = []

    def fake_entry_points():
        calls.append(1)
        return entry_points

    monkeypatch.setattr(plugins.importlib.metadata, "entry_points", fake_entry_points)
    return calls


# ── discovery ───────────────────────────────────────────────────────


def test_discover_instantiates_plugin_subclasses(monkeypatch):
    _install(monkeypatch, _EntryPoints({"ebuild.plugins": [_EntryPoint("rec", _Recorder)]}))

    found = plugins.discover_plugins()

    assert len(found) == 1
    assert isinstance(found[0], _Recorder)
    assert plugins.get_plugins() == found


def test_discover_ignores_other_groups(monkeypatch):
    _install(monkeypatch, _EntryPoints({"console_scripts": [_EntryPoint("rec", _Recorder)]}))

    assert plugins.discover_plugins() == []


def test_discover_supports_legacy_mapping_shape(monkeypatch):
    # Python < 3.10 returned {group: [entry points]} with no .select().
    _install(monkeypatch, {"ebuild.plugins": [_EntryPoint("rec", _Recorder)]})

    found = plugins.discover_plugins()

    assert [type(p) for p in found] == [_Recorder]


def test_discover_skips_non_plugin_and_failing_entry_points(monkeypatch, caplog):
    _install(
        monkeypatch,
        _EntryPoints(
            {
                "ebuild.plugins": [
                    _EntryPoint("not-a-class", "a string"),
                    _EntryPoint("wrong-class", _NotAPlugin),
                    _EntryPoint("broken", ImportError("missing dep")),
                    _EntryPoint("good", _Recorder),
                ]
            }
        ),
    )

    with caplog.at_level(logging.WARNING, logger="ebuild.plugins"):
        found = plugins.discover_plugins()

    assert [type(p) for p in found] == [_Recorder]
    text = caplog.text
    assert "not-a-class" in text and "wrong-class" in text
    assert "broken" in text and "missing dep" in text


def test_discover_survives_entry_point_api_failure(monkeypatch):
    def failing():
        raise OSError("metadata unreadable")

    monkeypatch.setattr(plugins.importlib.metadata, "entry_points", failing)

    assert plugins.discover_plugins() == []


def test_discover_caches_after_first_non_empty_result(monkeypatch):
    calls = _install(monkeypatch, _EntryPoints({"ebuild.plugins": [_EntryPoint("rec", _Recorder)]}))

    first = plugins.discover_plugins()
    second = plugins.discover_plugins()

    assert first is second
    assert len(calls) == 1


def test_get_plugins_returns_a_copy(monkeypatch):
    _install(monkeypatch, _EntryPoints({"ebuild.plugins": [_EntryPoint("rec", _Recorder)]}))
    plugins.discover_plugins()

    snapshot = plugins.get_plugins()
    snapshot.clear()

    assert len(plugins.get_plugins()) == 1


# ── lifecycle notifications ─────────────────────────────────────────


def _load(monkeypatch, *classes):
    eps = [_EntryPoint(c.__name__, c) for c in classes]
    _install(monkeypatch, _EntryPoints({"ebuild.plugins": eps}))
    return plugins.discover_plugins()


def test_notifications_reach_every_plugin_with_their_arguments(monkeypatch):
    (rec,) = _load(monkeypatch, _Recorder)
    ctx = BuildContext(target="stm32h7")
    res = BuildResult(success=True)
    profile = object()

    plugins.notify_pre_build(ctx)
    plugins.notify_post_build(ctx, res)
    plugins.notify_package_resolve("zlib", "1.3.1")
    plugins.notify_hardware_analyze(profile)

    assert rec.calls == [
        ("pre", ctx),
        ("post", ctx, res),
        ("resolve", "zlib", "1.3.1"),
        ("hw", profile),
    ]


def test_a_failing_plugin_does_not_stop_later_plugins(monkeypatch, caplog):
    exploding, rec = _load(monkeypatch, _Exploding, _Recorder)
    ctx = BuildContext()

    with caplog.at_level(logging.WARNING, logger="ebuild.plugins"):
        plugins.notify_pre_build(ctx)
        plugins.notify_post_build(ctx, BuildResult())
        plugins.notify_package_resolve("p", "1")
        plugins.notify_hardware_analyze(None)

    assert [c[0] for c in rec.calls] == ["pre", "post", "resolve", "hw"]
    for marker in ("boom-pre", "boom-post", "boom-resolve", "boom-hw"):
        assert marker in caplog.text


def test_notifications_with_no_plugins_are_no_ops():
    plugins.notify_pre_build(BuildContext())
    plugins.notify_post_build(BuildContext(), BuildResult())
    plugins.notify_package_resolve("p", "1")
    plugins.notify_hardware_analyze(None)


# ── CLI command registration (integration with a real Click group) ──


def test_plugin_commands_are_runnable_and_failures_are_isolated(monkeypatch, caplog):
    _load(monkeypatch, _Exploding, _Recorder)

    @click.group()
    def cli():
        pass

    with caplog.at_level(logging.WARNING, logger="ebuild.plugins"):
        plugins.register_plugin_commands(cli)

    result = CliRunner().invoke(cli, ["recorder-hello"])
    assert result.exit_code == 0, result.output
    assert "hello from plugin" in result.output
    assert "boom-cmd" in caplog.text


# ── base class defaults ─────────────────────────────────────────────


def test_base_hooks_are_no_ops_and_repr_names_plugin():
    plugin = PluginBase()

    plugin.on_pre_build(BuildContext())
    plugin.on_post_build(BuildContext(), BuildResult())
    plugin.on_package_resolve("p", "1")
    plugin.on_hardware_analyze(None)
    plugin.register_commands(None)

    assert repr(plugin) == "<Plugin unnamed-plugin v0.0.0>"
    assert repr(_Recorder()) == "<Plugin recorder v1.2.3>"


def test_dataclass_defaults_are_not_shared_between_instances():
    a, b = BuildContext(), BuildContext()
    a.layers.append("x")
    a.extra["k"] = 1

    assert b.layers == [] and b.extra == {}
    assert BuildContext().profile == "standard"

    r1, r2 = BuildResult(), BuildResult()
    r1.errors.append("e")
    assert r2.errors == [] and r2.success is False
