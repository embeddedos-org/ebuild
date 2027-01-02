# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""ebuild - EoS Build System & SDK Generator."""
def __getattr__(name):
    # Resolved on first use rather than at import: importlib.metadata pulls
    # in email, zipfile and csv, about a third of the CLI's start-up time,
    # and only --version and packaging need the value.
    if name == "__version__":
        from importlib.metadata import version, PackageNotFoundError

        try:
            # Distribution name, not import name: see [project].name in
            # pyproject.toml.
            value = version("embeddedos-ebuild")
        except PackageNotFoundError:
            # Fallback if the package is run directly without being installed
            value = "unknown"
        globals()["__version__"] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
