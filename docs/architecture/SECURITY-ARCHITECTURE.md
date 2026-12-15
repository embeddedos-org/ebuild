# ebuild: Security architecture

- Status: Proposed
- Last verified against: master at d30ae52
- Organisation design: EoS v10.2.1 (`.github/docs/ecosystem/`)

This file describes assets, trust boundaries, controls present in the repository and controls the organisation design requires. Open security findings are tracked through private security advisories (backlog item EI15); this document does not describe them.

## Assets

| Asset | Why it matters | Where |
| --- | --- | --- |
| ebuild source and vendored snapshots | Everything ebuild builds for users starts here | `ebuild/`, `core/eos`, `core/eboot`, `layers/` |
| Release artifacts | Wheels, sdist, checksums, SBOMs and signature bundles that users install | `.github/workflows/release.yml` |
| Hardware authorization inputs and verdicts | The pin, receipt and bundle decide whether protected generation may run (ADR-205) | `ebuild/eos_ai/hardware_contract.py`, `ebuild/eos_ai/hardware_verifier.py`, `ebuild/validation/receipts.py` |
| Protected generated outputs | Board, boot and SDK configuration derived from hardware facts | `ebuild/eos_ai/`, `ebuild/sdk_generator.py` |
| Package integrity data | Recipe and lock checksums bind downloaded sources to expected bytes | `ebuild/recipes/*.yaml`, `ebuild.lock` (`ebuild/packages/lockfile.py`) |
| Developer and CI hosts | ebuild runs native tools with the user's privileges | n/a |
| Target devices | `ebuild flash` writes images to hardware | `ebuild/firmware/flash.py` |
| CI publishing identity | OIDC token used for PyPI trusted publishing and Sigstore keyless signing | `.github/workflows/release.yml` (`id-token: write`) |

## Trust boundaries and zones

ADR-207 defines seven trust zones. ebuild, its CI lanes and simulation sit in **Z5** (engineering, CI, simulation and offline signing). ebuild never runs on a device (ADR-201). Device programming belongs to the factory and maintenance zone **Z4** under the eFirmware and eBoot programming contract (EC09, ADR-205).

```mermaid
flowchart LR
  subgraph Z5["Z5 engineering and CI"]
    DEV["Developer workstation: ebuild CLI"]
    PRCI["Pull-request CI lanes"]
    RELCI["Tag release lane: release.yml"]
  end
  subgraph EXT["Outside the organisation"]
    PKG["Package archive hosts and index"]
    LLM["Optional LLM endpoint"]
    PYPI["PyPI"]
    SIG["Sigstore"]
  end
  subgraph ORG["Organisation repositories"]
    HW["ePhysicalAI-PCB-Hardware-Designs receipts"]
    UP["eos, eBoot, eFirmware upstreams"]
  end
  subgraph Z4["Z4 maintenance and factory"]
    DEVICE["Target device"]
  end
  PROJ["Project content: build.yaml, native build scripts, hardware files"]
  PROJ -->|"untrusted input"| DEV
  PKG -->|"checksum-verified download"| DEV
  HW -->|"verified only against the consumer pin"| DEV
  UP -->|"pinned vendored copy or clone"| DEV
  DEV -.->|"opt-in"| LLM
  RELCI -->|"OIDC trusted publishing"| PYPI
  RELCI -->|"keyless signing"| SIG
  DEV -->|"ebuild flash: programming owner EI21"| DEVICE
```

Boundaries that the design names for ebuild:

- **Project content is untrusted.** Imports, plugins, build scripts, Git hooks, archives and downloads are treated as untrusted, and inspection must not execute project scripts (architecture.md §3.2, ADR-202 decision 5).
- **Producer claims are not trusted.** Consumers recompute eligibility from pinned bytes and never trust a producer flag (ADR-205 decision 4).
- **Pull-request CI is untrusted relative to release signing.** Fork pull requests are isolated from signing credentials (EB:B13, EI06).
- **ebuild is not a release authority.** It prepares candidates; an independent reviewer and a separate signer authorize (ADR-205 decision 1).

## Identities, keys and signing

- **Present.** `release.yml` job `pypi` publishes with PyPI trusted publishing (OIDC; no stored token is referenced), and job `release` signs every staged artifact with `cosign sign-blob` in keyless mode and generates CycloneDX and SPDX SBOMs and `SHA256SUMS.txt`. Both jobs run only on a tag push (`if: github.event_name == 'push'`), which `tests/unit/test_release_workflow.py` asserts.
- **Not yet exercised.** No tag run of `release.yml` has completed for v3.0.x (see [EXECUTION-FLOW.md](EXECUTION-FLOW.md)), so no signed ebuild release exists to verify.
- **Required (ADR-205, EB:B13).** Release signing follows the `.github` release rules with an independent reviewer who is not the change author (OD-7 names the reviewer); signing and evidence lanes run only in the allowlisted `release.yml`, `scheduled.yml` or `ci.yml` under the `.github` reusable-workflow-guard and approval gate; no new workflow file is added for signing.
- **Hardware authorization identity (EC03).** The gate binds canonical repository identity, full 40-character commit, contract version, schema-set and receipt-schema digests, product bundle and receipt digests, and product ID (`ebuild/eos_ai/hardware_contract.py` `ContractPin`, `VerificationRequest`).

## Supply-chain controls

| Control | Evidence |
| --- | --- |
| Recipes must carry a SHA-256 checksum; the fetcher refuses a recipe without one and verifies the archive before extraction | `ebuild/packages/fetcher.py`, `ebuild/packages/recipe.py` |
| Downloads are bounded (timeout, size cap) and written atomically | `ebuild/packages/fetcher.py` |
| `ebuild.lock` records version, URL and checksum per package | `ebuild/packages/lockfile.py`; `tests/unit/test_lockfile_cli.py` |
| Vendored eos and eBoot are pinned to full commits; new drift fails CI | `core/UPSTREAM.yaml`, `scripts/check_vendor_drift.py`, `.github/workflows/vendor-drift.yml` |
| Action references pinned by full commit SHA | `ci.yml`, `codeql.yml`, `deploy-pages.yml`, `linked-issue.yml`, `nightly.yml`, `scorecard.yml`, `simulation-test.yml`, `sync-release-branch.yml`, `vendor-drift.yml`, `video-build.yml`, `weekly.yml` under `.github/workflows/` |
| Static analysis and repository posture checks | `.github/workflows/codeql.yml`, `.github/workflows/scorecard.yml`; `ruff`, `mypy` in `ci.yml` |
| Release SBOMs, checksums and signatures | `.github/workflows/release.yml` job `release` |
| Licence metadata | `LICENSE`, `NOTICE`, `.reuse/dep5`; SPDX headers and DCO sign-off required by `CONTRIBUTING.md` (enforcement not verified) |

## Controls present today

| Control | Evidence |
| --- | --- |
| Code review: every path requires review by the `*` owners | `CODEOWNERS` |
| Linked-issue policy on pull requests through the organisation reusable workflow, pinned by commit | `.github/workflows/linked-issue.yml` |
| Single required CI gate that fails on any non-success result, `skipped` included | `.github/workflows/ci.yml` job `ci-gate` |
| Fail-closed hardware receipt verification: pin taken from consumer configuration, digests recomputed from disk, gate results recomputed from child checks, branches, tags, dirty sources and every non-pass result denied | `ebuild/eos_ai/hardware_verifier.py`, `ebuild/validation/receipts.py`, `README.md` "Pinned ePhysicalAI-PCB-Hardware-Designs validation gate"; `tests/unit/test_hardware_validation_gate.py`, `tests/unit/test_receipts.py` |
| Authorize-before-generate API: the callback runs only after a verified PASS | `ebuild/eos_ai/hardware_gate.py` |
| Optional LLM client restricted to `http` and `https` endpoints | `ebuild/eos_ai/llm_integration.py` (`_ALLOWED_SCHEMES`) |
| Read-only environment diagnosis | `ebuild/system/doctor.py` |
| Offline mode for the package index and fetcher | `ebuild/packages/index_sync.py` (`is_offline`, `EBUILD_OFFLINE`), `ebuild/packages/fetcher.py` |
| Vulnerability disclosure policy | `SECURITY.md`; engineering rules in `SECURITY-STANDARDS.md` |

## Controls the design requires

These are design requirements, phrased generically; each names its source.

- **Protected generation (ADR-205, EB:B02a, EB:B02b, EI03).** Every protected generator, export and cache restore passes `HardwareGenerationGate` for the same pinned bundle before any callback, output or cache materialization; previews and cache hits never bypass it; denial tests assert no output mutation; rights and scope admission follows the gate; designs not marked redistributable produce no remixable output.
- **Untrusted project input (architecture.md §3.2, EB:B04, EB:B05).** Detection and inspection never execute project scripts; planned tasks declare argv, cwd, inputs, outputs, tools and environment and never concatenate shell strings from YAML; overlays are written only on explicit `--apply`.
- **Release lane (EB:B13, EI06).** Signing and evidence only in allowlisted workflows under the reusable-workflow-guard and approval gate; fork pull requests isolated from signing credentials; publishing only from a green run; every action pinned by full commit SHA; hashed lock files; reuse of `reusable-sbom` and `reusable-kev-scan` with one KEV owner; artifact manifest, SBOM and provenance verified, and a denied release tested.
- **Pinned inputs (EB:B01, EB:B03).** Builds use pinned component revisions by default with an explicit, recorded override; one pin source for component URLs; `layers/*` under provenance pins and the drift guard.
- **Cache isolation (EB:B07, EB:B16).** Action keys never include secret values; one tenant's private artifacts are never restored to another; signing, flash, secret and network tasks are non-cacheable by default.
- **Device programming (EI10, EI21, EC09).** One named programming owner; programming verifies the target identity, binds a pinned artifact digest and requires operator confirmation; agents, pull-request CI and browsers can neither sign nor perform irreversible programming.
- **Consent (end-to-end flow stage 4, architecture.md §3.2).** No automatic download of tools or licensed SDKs without explicit consent; offline mode means no undeclared network retrieval.
- **Admission (EI15).** A component with an open private P0 or P1 finding cannot enter a profile until the finding is fixed or its owner records an acceptance decision.

## Current state

ebuild has a clear consumer-side authorization model for hardware-derived generation, checksum-bound package downloads, pinned vendored sources with a drift ratchet, a single fail-on-anything CI gate and a release workflow that is designed to sign and publish with OIDC identities. The release workflow has not yet produced a signed release (see [EXECUTION-FLOW.md](EXECUTION-FLOW.md)). ADR-205 and ADR-207 are not ratified in this repository.

## Target state (v10.2.1)

ebuild operates as a Z5 engineering tool that prepares candidates and never acts as release, factory or field authority (ADR-205, ADR-207); every protected entry point is gated (EB:B02a, EB:B02b); its release lane meets EB:B13 and EI06; its inputs are pinned (EB:B01, EB:B03); and it is admitted to profiles through the EI15 track.

## Gaps that are not security findings

| Gap | Evidence | Tracked by |
| --- | --- | --- |
| ADR-205 is not ratified here, and ADR-207 is not referenced by a local record | No `decisions/` directory at d30ae52 | EI17 ([ebuild#571](https://github.com/embeddedos-org/ebuild/issues/571)), [ebuild#573](https://github.com/embeddedos-org/ebuild/issues/573) |
| `SECURITY.md` "Supported Versions" names 0.1.x while the package is 3.0.1 | `SECURITY.md`; `pyproject.toml` | EB:B01 ([ebuild#556](https://github.com/embeddedos-org/ebuild/issues/556)) |
| `SECURITY.md`, `NOTICE` and `docs/compliance/ISO_20243_OTTPS.md` state ISO/IEC 20243 alignment and supply-chain properties (for example reproducible builds) that this set could not verify; the adoption map classes the compliance documents as unsupported claims (EBUILD-001) | `SECURITY.md`, `NOTICE`, `docs/compliance/`, `docs/certification/CERTIFICATION_ROADMAP.md`, `docs/qms/quality_management_system.md` | EI16 ([.github#57](https://github.com/embeddedos-org/.github/issues/57)) |
| No signed ebuild release exists to verify | `gh run list --workflow release.yml` (v3.0.0 and v3.0.1 failed) | EI06 ([ebuild#569](https://github.com/embeddedos-org/ebuild/issues/569)) |
| Release reviewer and named owners are undecided | `CODEOWNERS` has one `*` rule; OD-7 | OD-7; EI12 ([embeddedos-stack#69](https://github.com/embeddedos-org/embeddedos-stack/issues/69)); EI06 |
