# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A failed kernel or firmware build must show the tool's own error.

stderr was decoded as strict UTF-8. Compilers and make write in the host's
code page (or quote a source line in another encoding), and one such byte
raised UnicodeDecodeError in place of the builder's error, so the user was
told about a codec instead of the failed build.
"""

from types import SimpleNamespace

import pytest

from ebuild.firmware import firmware
from ebuild.firmware.firmware import FirmwareBuilder, FirmwareError
from ebuild.system import kernel
from ebuild.system.kernel import KernelBuilder, KernelError

#: "Schlüssel fehlt" as a German Windows or Latin-1 host writes it.
STDERR = b"main.c:3: Fehler: Schl\xfcssel fehlt"


def _tool(monkeypatch, module, *codes):
    results = iter(codes)
    monkeypatch.setattr(
        module.subprocess, "run",
        lambda *_a, **_k: SimpleNamespace(returncode=next(results), stderr=STDERR))


@pytest.mark.parametrize("rtos, codes", [
    ("zephyr", [1]),
    ("freertos", [1]),
    ("freertos", [0, 1]),
    ("nuttx", [1]),
    ("generic", [1]),
    ("generic", [0, 1]),
])
def test_firmware_error_keeps_the_tool_output(tmp_path, monkeypatch, rtos, codes):
    _tool(monkeypatch, firmware, *codes)

    with pytest.raises(FirmwareError, match="main.c:3: Fehler"):
        FirmwareBuilder(tmp_path).build(tmp_path, rtos=rtos)


@pytest.mark.parametrize("step, codes", [
    (lambda b, p: b.configure(p), [1]),
    (lambda b, p: b.build(p), [1]),
    (lambda b, p: b.build_modules(p, p / "out"), [1]),
    (lambda b, p: b.build_modules(p, p / "out"), [0, 1]),
])
def test_kernel_error_keeps_the_tool_output(tmp_path, monkeypatch, step, codes):
    _tool(monkeypatch, kernel, *codes)

    with pytest.raises(KernelError, match="main.c:3: Fehler"):
        step(KernelBuilder(tmp_path / "build"), tmp_path)
