# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A malformed receipt is denied, never raised as an exception.

validate_receipts() documents that validation failures are "never raised": a
caller acts on the verdict alone. Four inputs broke that: a receipt that is
not UTF-8, one nested too deeply for the JSON parser, a check whose status is
a list or object, and a bundle file that cannot be read.
"""

import hashlib
import json

import pytest

from ebuild.validation import receipts
from ebuild.validation.receipts import GATES, ReceiptPin, validate_receipts

COMMIT = "a" * 40
CONTRACT_VERSION = "0.1.0"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _bundle_digest(entries):
    digest = hashlib.sha256()
    for rel, hex_digest in sorted(entries):
        digest.update(f"{rel}\0{hex_digest}\n".encode("utf-8"))
    return digest.hexdigest()


@pytest.fixture
def bundle(tmp_path):
    """A self-consistent receipt + bundle that must authorize."""
    bundle_dir = tmp_path / "bundle"
    (bundle_dir / "cad").mkdir(parents=True)
    files = {
        "cad/board.kicad_pcb": b"board-bytes",
        "report.json": b"{}",
    }
    for rel, data in files.items():
        (bundle_dir / rel).write_bytes(data)
    entries = [(rel, _sha(data)) for rel, data in files.items()]
    receipt = {
        "product_id": "eos-test-product",
        "ecad_commit": COMMIT,
        "contract_version": CONTRACT_VERSION,
        "schema_digest": _sha(b"schema-bytes"),
        "bundle_digest": _bundle_digest(entries),
        "files": [{"path": rel, "sha256": h} for rel, h in entries],
        "gates": [
            {"gate": g, "status": "PASS", "checks": [{"id": f"{g}-1", "status": "PASS"}]}
            for g in GATES
        ],
        "result": "PASS",
    }
    receipt_path = tmp_path / "receipt.json"
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    pin = ReceiptPin(
        ecad_commit=COMMIT,
        contract_version=CONTRACT_VERSION,
        schema_digest=receipt["schema_digest"],
        bundle_digest=receipt["bundle_digest"],
    )
    return tmp_path, bundle_dir, receipt_path, receipt, pin


def _write(receipt_path, receipt):
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")


def test_receipt_that_is_not_utf8_is_denied(bundle):
    _, bundle_dir, receipt_path, _, pin = bundle
    receipt_path.write_bytes(b'{"product_id": "\xff\xfe"}')

    verdict = validate_receipts(receipt_path, bundle_dir, pin)

    assert not verdict.authorized
    assert any("cannot be read" in r for r in verdict.reasons)


def test_receipt_nested_too_deeply_is_denied(bundle):
    _, bundle_dir, receipt_path, _, pin = bundle
    receipt_path.write_text("[" * 200_000, encoding="utf-8")

    verdict = validate_receipts(receipt_path, bundle_dir, pin)

    assert not verdict.authorized
    assert any("not valid JSON" in r for r in verdict.reasons)


@pytest.mark.parametrize("status", [["PASS"], {"PASS": True}])
def test_check_status_of_the_wrong_type_is_denied(bundle, status):
    _, bundle_dir, receipt_path, receipt, pin = bundle
    receipt["gates"][0]["checks"][0]["status"] = status
    _write(receipt_path, receipt)

    verdict = validate_receipts(receipt_path, bundle_dir, pin)

    assert not verdict.authorized
    assert verdict.gate_statuses[GATES[0]] == "FAIL"


def test_unreadable_bundle_file_is_denied(bundle, monkeypatch):
    _, bundle_dir, receipt_path, _, pin = bundle

    def refuse(path):
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr(receipts, "sha256_file", refuse)

    verdict = validate_receipts(receipt_path, bundle_dir, pin)

    assert not verdict.authorized
    assert any("report.json" in r and "cannot be read" in r for r in verdict.reasons)
