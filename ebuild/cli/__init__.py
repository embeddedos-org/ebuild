# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""ebuild.cli — Command-line interface modules."""
def __getattr__(name):
    # Lazy, and read from the package so the metadata is looked up once.
    if name == "__version__":
        import ebuild

        return ebuild.__version__
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
