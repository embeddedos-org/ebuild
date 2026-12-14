# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""ebuild.cli — Command-line interface modules."""


def __getattr__(name: str) -> str:
    """Resolve ``__version__`` lazily from the top-level package (PEP 562).

    Kept so ``ebuild.cli.__version__`` still works; the lookup itself, and
    the reason it is deferred, live in ``ebuild/__init__.py``.
    """
    if name != "__version__":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    import ebuild

    return ebuild.__version__
