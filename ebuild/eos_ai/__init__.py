# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""ebuild EoS AI module — AI-assisted hardware analysis and build orchestration.

Analyzes hardware design docs, schematics, BOMs, and datasheets to generate
validated build configs for eos (OS) and eboot (bootloader) projects.
Works offline with built-in rule engine. Optional LLM backend for advanced analysis.

The public classes are imported on first use (PEP 562), not when the package
is. Importing one submodule, such as ``ebuild.eos_ai.hardware_contract``, no
longer loads every other submodule and their dependencies (PyYAML, urllib,
xml.etree) with it.
"""

from importlib import import_module
from typing import TYPE_CHECKING, Any

#: Public name -> submodule that defines it.
_EXPORTS = {
    # Always available — no external dependencies
    "EosHardwareAnalyzer": "eos_hw_analyzer",
    "EosProjectGenerator": "eos_project_generator",
    # Always available — component database and parsers
    "ComponentDB": "component_db",
    "KiCadParser": "kicad_parser",
    "EagleParser": "eagle_parser",
    "LLMClient": "llm_integration",
    # Require pyyaml
    "EosConfigGenerator": "eos_config_generator",
    "EosConfigValidator": "eos_validator",
    "EosBootIntegrator": "eos_boot_integrator",
}

#: Names that are None, not an ImportError, when pyyaml is absent.
_OPTIONAL = frozenset({"EosConfigGenerator", "EosConfigValidator", "EosBootIntegrator"})

#: Submodules the package used to import eagerly, so ``ebuild.eos_ai.<name>``
#: stays reachable as an attribute without an explicit import.
_SUBMODULES = frozenset(_EXPORTS.values())

if TYPE_CHECKING:
    from ebuild.eos_ai.component_db import ComponentDB
    from ebuild.eos_ai.eagle_parser import EagleParser
    from ebuild.eos_ai.eos_boot_integrator import EosBootIntegrator
    from ebuild.eos_ai.eos_config_generator import EosConfigGenerator
    from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer
    from ebuild.eos_ai.eos_project_generator import EosProjectGenerator
    from ebuild.eos_ai.eos_validator import EosConfigValidator
    from ebuild.eos_ai.kicad_parser import KiCadParser
    from ebuild.eos_ai.llm_integration import LLMClient


def __getattr__(name: str) -> Any:
    if name in _EXPORTS:
        try:
            value = getattr(import_module(f"{__name__}.{_EXPORTS[name]}"), name)
        except ImportError:
            if name not in _OPTIONAL:
                raise
            # When pyyaml is absent these stay None and callers test for
            # truthiness, as before.
            value = None
    elif name in _SUBMODULES:
        value = import_module(f"{__name__}.{name}")
    else:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    globals()[name] = value
    return value


def __dir__() -> list:
    return sorted(set(globals()) | set(_EXPORTS) | _SUBMODULES)


__all__ = [
    "EosHardwareAnalyzer",
    "EosProjectGenerator",
    "EosConfigGenerator",
    "EosConfigValidator",
    "EosBootIntegrator",
    "ComponentDB",
    "KiCadParser",
    "EagleParser",
    "LLMClient",
]
