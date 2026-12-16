# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""pack_image.sh must have Unix line endings on every host.

It was written with ``Path.write_text``, which translates ``\\n`` to the host
line separator, so a script generated on Windows started ``#!/bin/bash\\r``.
Reading the file as text hides this, so this test reads raw bytes.
"""

from pathlib import Path

from ebuild.eos_ai.eos_boot_integrator import EosBootIntegrator


def test_pack_script_has_unix_line_endings(tmp_path: Path) -> None:
    boot_yaml = tmp_path / "boot.yaml"
    boot_yaml.write_text("boot:\n  board: demo\n  flash_size: 1048576\n", encoding="utf-8")
    outputs = EosBootIntegrator(str(tmp_path / "gen")).generate_from_boot_yaml(str(boot_yaml))

    data = outputs["pack_script"].read_bytes()
    assert data.startswith(b"#!/bin/bash\n")
    assert b"\r" not in data
