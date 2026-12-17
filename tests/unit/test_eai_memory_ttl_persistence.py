# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Changing an entry's TTL also changes whether it is saved to disk.

Only creating an entry set the flag: a permanent key given a TTL was still
saved, and reloaded without an expiry; a key made permanent was never saved.
"""

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = needs_c_compiler

HARNESS = r"""
#include "eai_fw/memory.h"

static eai_fw_memory_t mem;

int main(int argc, char **argv) {
    eai_fw_mem_init(&mem, argv[1]);
    eai_fw_mem_set(&mem, "s", "expires", "a", 0);
    eai_fw_mem_set(&mem, "s", "expires", "b", 60);
    eai_fw_mem_set(&mem, "s", "kept", "a", 60);
    eai_fw_mem_set(&mem, "s", "kept", "b", 0);
    eai_fw_mem_set(&mem, "s", "always", "a", 0);
    eai_fw_mem_set(&mem, "s", "always", "b", 0);
    return eai_fw_mem_save(&mem);
}
"""


def test_only_entries_without_an_expiry_are_saved(tmp_path):
    assert run(build(tmp_path, "eai", HARNESS), tmp_path).returncode == 0
    saved = (tmp_path / "memory.dat").read_text().splitlines()
    assert saved == ["s|kept|b", "s|always|b"]
