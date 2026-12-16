# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""An arm-none-eabi SDK must not tell CMake that the target runs Linux.

Every generated ``toolchain.cmake`` said ``CMAKE_SYSTEM_NAME Linux``. With that
CMake adds Linux link flags and checks the compiler by linking an executable,
neither of which a bare-metal toolchain supports. The hand-written
``arm-none-eabi`` toolchain files in eos and eBoot use ``Generic``.
"""

from pathlib import Path

import pytest

from ebuild.sdk_generator import TARGET_ARCH, generate_sdk


def _toolchain(target: str, tmp_path: Path) -> str:
    return (Path(generate_sdk(target, str(tmp_path))) / "toolchain.cmake").read_text()


@pytest.mark.parametrize(
    "target", [t for t, i in TARGET_ARCH.items() if i["triplet"] == "arm-none-eabi"]
)
def test_bare_metal_targets_are_generic(target: str, tmp_path: Path) -> None:
    text = _toolchain(target, tmp_path)
    assert "set(CMAKE_SYSTEM_NAME Generic)" in text
    assert "set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)" in text


@pytest.mark.parametrize(
    "target", [t for t, i in TARGET_ARCH.items() if "-linux-gnu" in i["triplet"]]
)
def test_linux_targets_stay_linux(target: str, tmp_path: Path) -> None:
    text = _toolchain(target, tmp_path)
    assert "set(CMAKE_SYSTEM_NAME Linux)" in text
    assert "CMAKE_TRY_COMPILE_TARGET_TYPE" not in text
