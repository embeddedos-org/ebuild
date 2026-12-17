# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""ebuild.eos_ai imports its public classes on first use.

Importing one submodule must not load the others, and every name the package
exported eagerly is still reachable from it, as the same object.
"""

import subprocess
import sys

import pytest

import ebuild.eos_ai as eos_ai

EXPORTS = {
    "EosHardwareAnalyzer": "ebuild.eos_ai.eos_hw_analyzer",
    "EosProjectGenerator": "ebuild.eos_ai.eos_project_generator",
    "EosConfigGenerator": "ebuild.eos_ai.eos_config_generator",
    "EosConfigValidator": "ebuild.eos_ai.eos_validator",
    "EosBootIntegrator": "ebuild.eos_ai.eos_boot_integrator",
    "ComponentDB": "ebuild.eos_ai.component_db",
    "KiCadParser": "ebuild.eos_ai.kicad_parser",
    "EagleParser": "ebuild.eos_ai.eagle_parser",
    "LLMClient": "ebuild.eos_ai.llm_integration",
}


def test_all_lists_every_export():
    assert sorted(eos_ai.__all__) == sorted(EXPORTS)


@pytest.mark.parametrize("name", sorted(EXPORTS))
def test_export_is_the_submodule_class(name):
    module = sys.modules.get(EXPORTS[name]) or __import__(EXPORTS[name], fromlist=[name])
    assert getattr(eos_ai, name) is getattr(module, name)
    assert name in dir(eos_ai)


def test_star_import_and_submodule_attributes():
    namespace = {}
    exec("from ebuild.eos_ai import *", namespace)
    assert set(EXPORTS) <= set(namespace)
    assert eos_ai.kicad_parser.KiCadParser is eos_ai.KiCadParser
    assert eos_ai.llm_integration.LLMClient is eos_ai.LLMClient


def test_unknown_name_is_an_attribute_error():
    with pytest.raises(AttributeError):
        eos_ai.NoSuchThing  # noqa: B018
    with pytest.raises(ImportError):
        exec("from ebuild.eos_ai import NoSuchThing", {})


def test_one_submodule_does_not_load_the_rest():
    code = (
        "import sys, ebuild.eos_ai.hardware_contract\n"
        "print(sorted(m for m in sys.modules if m.startswith('ebuild.eos_ai.')))\n"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    ).stdout.strip()
    assert out == "['ebuild.eos_ai.hardware_contract']"
