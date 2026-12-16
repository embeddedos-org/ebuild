# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A pinned file that is not a valid JSON Schema must produce a denial.

``check_schema`` raises ``SchemaError``, which is not a ValueError. It left
``verify()`` as an exception, so the caller got no VerificationResult and no
denial evidence.
"""

import json
from dataclasses import replace

import pytest

from ebuild.eos_ai.hardware_contract import calculate_schema_set_sha256
from ebuild.eos_ai.hardware_verifier import HardwareReceiptVerifier
from tests.unit.test_hardware_validation_gate import SyntheticContractFixture


@pytest.mark.parametrize("repin", [True, False], ids=["pinned", "tampered"])
def test_malformed_schema_is_denied(tmp_path, repin: bool) -> None:
    contract = SyntheticContractFixture(tmp_path)
    path = contract.schema_path.parent / "bundle.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    schema["type"] = "no-such-type"
    path.write_text(json.dumps(schema), encoding="utf-8")
    if repin:
        contract.pin = replace(
            contract.pin,
            schema_set_sha256=calculate_schema_set_sha256(contract.schema_path.parent),
        )

    result = HardwareReceiptVerifier().verify(contract.request)

    assert result.authorized is False
    assert "INVALID_SCHEMA_SET" in result.denial_codes
