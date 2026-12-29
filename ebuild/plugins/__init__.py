# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Plugin system for ebuild.

Discovers and loads plugins via Python entry points.
Plugins extend build lifecycle, CLI commands, and package resolution.
"""

from __future__ import annotations

import importlib.metadata
import logging
from typing import Any, List, Mapping, cast

from ebuild.plugins.base import PluginBase

logger = logging.getLogger(__name__)

_loaded_plugins: List[PluginBase] = []


def discover_plugins() -> List[PluginBase]:
    """Discover and instantiate all registered ebuild plugins.

    Scans the ``ebuild.plugins`` entry point group for registered
    plugin classes and instantiates them.

    Returns:
        List of instantiated plugin objects.
    """
    global _loaded_plugins

    if _loaded_plugins:
        return _loaded_plugins

    plugins: List[PluginBase] = []

    try:
        entry_points = importlib.metadata.entry_points()
        if hasattr(entry_points, "select"):
            eps = entry_points.select(group="ebuild.plugins")
        else:
            # Before 3.10, entry_points() returned a mapping of group name
            # to entry points. The stubs only model the modern EntryPoints, so
            # spell the old shape out rather than widen the ignore: the
            # `# type: ignore[attr-defined]` that was here named the wrong
            # error code, and mypy failed on the line anyway.
            eps = cast(Mapping[str, Any], entry_points).get("ebuild.plugins", [])

        for ep in eps:
            try:
                plugin_class = ep.load()
                if isinstance(plugin_class, type) and issubclass(plugin_class, PluginBase):
                    plugin = plugin_class()
                    plugins.append(plugin)
                    logger.info("Loaded plugin: %s v%s", plugin.name, plugin.version)
                else:
                    logger.warning(
                        "Entry point '%s' is not a PluginBase subclass, skipping",
                        ep.name,
                    )
            except Exception as exc:
                logger.warning("Failed to load plugin '%s': %s", ep.name, exc)
    except Exception as exc:
        logger.debug("Plugin discovery failed: %s", exc)

    _loaded_plugins = plugins
    return plugins


def get_plugins() -> List[PluginBase]:
    """Return the list of currently loaded plugins."""
    return list(_loaded_plugins)


def _dispatch(hook: str, *args) -> None:
    """Call *hook* on every loaded plugin; log and skip a plugin that raises."""
    for plugin in _loaded_plugins:
        try:
            getattr(plugin, hook)(*args)
        except Exception as exc:
            # The hook name goes into the format string, not the arguments,
            # so each log record is the same as when every hook was spelt out.
            logger.warning(f"Plugin '%s' {hook} failed: %s", plugin.name, exc)


def notify_pre_build(context) -> None:
    """Notify all plugins of a pre-build event."""
    _dispatch("on_pre_build", context)


def notify_post_build(context, result) -> None:
    """Notify all plugins of a post-build event."""
    _dispatch("on_post_build", context, result)


def notify_package_resolve(package_name: str, version: str) -> None:
    """Notify all plugins of a package resolution event."""
    _dispatch("on_package_resolve", package_name, version)


def notify_hardware_analyze(profile) -> None:
    """Notify all plugins of a hardware analysis event."""
    _dispatch("on_hardware_analyze", profile)


def register_plugin_commands(cli) -> None:
    """Let all plugins register custom CLI commands."""
    _dispatch("register_commands", cli)
