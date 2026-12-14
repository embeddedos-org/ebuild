# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""ebuild - EoS Build System & SDK Generator."""

# Distribution name, not import name: see [project].name in pyproject.toml.
_DISTRIBUTION = "embeddedos-ebuild"


def __getattr__(name: str) -> str:
    """Resolve ``__version__`` on first access (PEP 562).

    Looking the version up eagerly imported ``importlib.metadata`` and
    scanned ``sys.path`` for distributions on every ``import ebuild``,
    which was about a third of CLI start-up time even for commands that
    never print a version. The value is cached in module globals after the
    first lookup, so this function runs at most once for it.
    """
    if name != "__version__":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    from importlib.metadata import PackageNotFoundError, version

    try:
        # Dynamically pull the version from pyproject.toml package metadata
        value = version(_DISTRIBUTION)
    except PackageNotFoundError:
        # Fallback if the package is run directly without being installed
        value = "unknown"
    globals()["__version__"] = value
    return value
