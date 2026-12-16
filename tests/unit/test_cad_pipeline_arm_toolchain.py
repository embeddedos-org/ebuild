# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The CAD pipeline must target the CPU the board declares.

The linker script, the recipe and the CMake toolchain were hard-coded for
64-bit Arm. A Cortex-M4 board got ``aarch64-linux-gnu-gcc -mcpu=cortex-m4
-mabi=lp64`` and an ``elf64-littleaarch64`` linker script: a compiler that
does not know the core, and an output format the part cannot run.
"""

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SAMPLE = REPO / "samples" / "eos_reference_board.kicad_pcb"


@pytest.fixture
def generate(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "cad_pipeline", REPO / "tools" / "cad_pipeline.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)

    def run(arch, core):
        board_file = tmp_path / "board.kicad_pcb"
        board_file.write_text(
            SAMPLE.read_text(encoding="utf-8")
            .replace('"aarch64"', f'"{arch}"').replace('"cortex-a57"', f'"{core}"'),
            encoding="utf-8")
        board = tool.parse_kicad_pcb(str(board_file))
        return (tool.gen_linker_script(board), tool.gen_recipe_yaml(board),
                tool.gen_cmake_toolchain(board))

    return run


@pytest.mark.parametrize("arch, core, flags", [
    ("arm", "cortex-m4", "-march=armv7e-m+fp -mcpu=cortex-m4 -mthumb"),
    ("armv7e-m", "cortex-m7", "-mcpu=cortex-m7 -mthumb"),
    ("arm", "cortex-r5", "-mcpu=cortex-r5"),
])
def test_a_32_bit_board_gets_the_32_bit_toolchain(generate, arch, core, flags):
    script, recipe, cmake = generate(arch, core)

    assert 'OUTPUT_FORMAT("elf32-littlearm")\nOUTPUT_ARCH(arm)\n' in script
    assert 'set(CROSS_COMPILE "arm-none-eabi-")' in cmake
    assert f'set(CPU_FLAGS "{flags}")' in cmake
    assert recipe.count("arm-none-eabi-") == 3
    assert "aarch64" not in script + recipe + cmake


@pytest.mark.parametrize("arch, core, march", [
    ("aarch64", "cortex-a57", "armv8-a"),
    ("arm64", "cortex-a72", "armv8-a+crc"),
])
def test_a_64_bit_board_is_unchanged(generate, arch, core, march):
    script, recipe, cmake = generate(arch, core)

    assert 'OUTPUT_FORMAT("elf64-littleaarch64")\nOUTPUT_ARCH(aarch64)\n' in script
    assert 'set(CROSS_COMPILE "aarch64-linux-gnu-")' in cmake
    assert f'set(CPU_FLAGS "-march={march} -mcpu={core} -mabi=lp64")' in cmake
    assert recipe.count("aarch64-linux-gnu-") == 3


def test_an_unknown_architecture_is_an_error(generate):
    with pytest.raises(ValueError, match="riscv64"):
        generate("riscv64", "rv64gc")
