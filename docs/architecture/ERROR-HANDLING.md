# ebuild: Error handling

- Status: Proposed
- Last verified against: master at d30ae52
- Organisation design: EoS v10.2.1 (`.github/docs/ecosystem/`)

## Error model and codes

ebuild reports errors as Python exceptions inside the process and as process exit codes at the CLI boundary. There are no namespaced status codes (EC17 is a target). The hardware gate is the one place with stable machine-readable codes: each denial carries a code from a fixed set.

**Exception types** (one per module; 21 classes found by `rg '^class \w+\(.*(Error|Exception|Denied)' ebuild`):

| Area | Exceptions | Base | Path |
| --- | --- | --- | --- |
| Configuration and graph | `ConfigError`, `CycleError`, `SchedulerError` | `Exception` | `ebuild/core/config.py`, `ebuild/core/graph.py`, `ebuild/core/scheduler.py` |
| Backends and toolchains | `UnknownBackendError` (`ValueError`, `RuntimeError`), `ToolchainError`, `FootprintError` (`RuntimeError`), `FirmwareImageError` (`RuntimeError`) | As shown | `ebuild/build/dispatch.py`, `ebuild/build/toolchain.py`, `ebuild/build/footprint.py`, `ebuild/build/firmware_image.py` |
| Packages | `RecipeError`, `ResolveError`, `FetchError`, `BuildError`, `LockfileError`, `IndexSyncError`, `ProfileError` | `Exception` | `ebuild/packages/` |
| Firmware, device, system | `FirmwareError`, `FlashError`, `RootfsError`, `KernelError`, `ImageError` | `Exception` | `ebuild/firmware/`, `ebuild/system/` |
| Simulation | `SimError` (a `click.ClickException`: exit 1, no traceback) | `click.ClickException` | `ebuild/cli/golden_path.py` |
| Hardware authorization | `GenerationDenied` carrying the `VerificationResult`; `ValueError` from `ContractPin` and `VerificationRequest` validation; `ReceiptVerdict.reasons` for the CLI | `RuntimeError`, `ValueError` | `ebuild/eos_ai/hardware_contract.py`, `ebuild/validation/receipts.py` |

**Errors returned as values** (not raised): `LLMResponse.error` from `LLMClient.analyze` (`ebuild/eos_ai/llm_integration.py`); `ValidationResult` errors and warnings from `EosConfigValidator` (`ebuild/eos_ai/eos_validator.py`); `Check.status` from the doctor (`ebuild/system/doctor.py`); `SyncResult` from the index sync (`ebuild/packages/index_sync.py`).

**Exit codes** at the CLI boundary:

| Code | Meaning | Where |
| --- | --- | --- |
| 0 | Command completed and, where it verifies something, the check passed | All commands |
| 1 | Failure: build, test, simulation, receipt denial, missing required tool, SDK fallback target | `raise SystemExit(1)` and `ClickException` in `ebuild/cli/commands.py`, `ebuild/cli/integration.py`, `ebuild/cli/golden_path.py` |
| 2 | Command refused: `quantize` (no backend; writes nothing), `model register` with a missing file; Click usage errors | `ebuild/cli/commands.py` (`quantize`, `model register`); Click default |
| 1 from `doctor` | At least one check has status `missing`; `warn` does not fail | `ebuild/system/doctor.py` `exit_code` |
| Runner's own code | `ebuild test` propagates the native runner's exit code | `ebuild/cli/commands.py` `test`; [`docs/cli-test.md`](../cli-test.md) |

Subprocess failures are reformatted for the user (`_format_subprocess_failure`, `_format_missing_tool` in `ebuild/cli/commands.py`), and Ninja diagnostics are replayed from stdout and stderr when a build fails.

### Hardware authorization result vocabulary

`ebuild/eos_ai/hardware_contract.py` defines the EC03 vocabulary the verifier recomputes:

| Enum | Values |
| --- | --- |
| `Verdict` | `PASS`, `FAIL`, `WARNING`, `NOT_RUN`, `BLOCKED`, `INCONCLUSIVE` |
| `ExecutionStatus` | `completed`, `skipped`, `unavailable`, `timed_out`, `crashed` |

`VerificationResult.authorized` is true only when there is no denial, the gates are exactly `V0` to `V4` in order and every recomputed gate verdict is `PASS`.

### Hardware authorization denial codes

`HardwareReceiptVerifier` appends one `DenialEvidence(code, location, message)` per failed check (`ebuild/eos_ai/hardware_verifier.py`, `_deny`); `VerificationResult.denial_codes` returns them in discovery order and `GenerationDenied` names them in its message. The codes in the module at d30ae52, grouped:

| Group | Codes |
| --- | --- |
| Source identity and provenance | `SOURCE_REPOSITORY_MISMATCH`, `SOURCE_COMMIT_MISMATCH`, `CONTRACT_VERSION_MISMATCH`, `RECEIPT_PIN_MISMATCH`, `DIRTY_SOURCE`, `INVALID_SOURCE`, `PROVENANCE_MISMATCH`, `MISSING_TOOL_PROVENANCE`, `DUPLICATE_TOOL` |
| Digests and sizes | `DIGEST_MISMATCH`, `SCHEMA_SET_DIGEST_MISMATCH`, `INPUT_DIGEST_MISMATCH`, `EVIDENCE_DIGEST_MISMATCH`, `RECEIPT_SIZE_MISMATCH`, `DOCUMENT_SIZE_MISMATCH` |
| Schema and document validity | `INVALID_SCHEMA_SET`, `SCHEMA_ID_MISMATCH`, `SCHEMA_VALIDATION_FAILED`, `BUNDLE_SCHEMA_MISMATCH`, `INVALID_JSON`, `INVALID_DOCUMENT`, `INVALID_REQUIREMENTS`, `INVALID_BUNDLE_REFERENCE`, `MISSING_BUNDLE_DOCUMENT`, `MISSING_BUNDLE_DOCUMENTS`, `MISSING_RECEIPT`, `ARTIFACT_UNREADABLE`, `UNSAFE_RECEIPT_PATH` |
| Cross-document consistency | `PRODUCT_MISMATCH`, `CROSS_DOCUMENT_PRODUCT_MISMATCH`, `CROSS_DOCUMENT_SOURCE_MISMATCH`, `CROSS_DOCUMENT_INPUT_MISMATCH`, `REQUIREMENT_CATALOG_MISMATCH`, `REQUIREMENT_GATE_MISMATCH`, `REQUIREMENT_COVERAGE_INCOMPLETE`, `UNKNOWN_REQUIREMENT`, `CONTRACT_GATE_SCOPE_MISMATCH`, `CHECK_GATE_MISMATCH` |
| Gates, checks and aggregates | `MISSING_GATES`, `DUPLICATE_GATE`, `INVALID_GATE`, `INVALID_CHECK`, `MISSING_REQUIRED_CHECKS`, `REQUIRED_CHECK_NOT_PASS`, `VALIDATION_NOT_PASSING`, `INVALID_PASS_STATE`, `EXECUTION_INCOMPLETE`, `GATE_AGGREGATE_MISMATCH`, `EXECUTION_AGGREGATE_MISMATCH`, `OVERALL_AGGREGATE_MISMATCH`, `ELIGIBILITY_MISMATCH` |
| Evidence | `MISSING_EVIDENCE`, `INVALID_EVIDENCE`, `INVALID_EVIDENCE_INDEX`, `UNINDEXED_EVIDENCE`, `DUPLICATE_EVIDENCE`, `EVIDENCE_UNREADABLE`, `EVIDENCE_RECEIPT_MISMATCH` |

`ebuild receipts validate` (`ebuild/validation/receipts.py`) reports human-readable `reasons` instead of these codes; the two implementations are tracked in [ebuild#590](https://github.com/embeddedos-org/ebuild/issues/590).

## Timeouts and retries

| Operation | Timeout | Retry | Path |
| --- | --- | --- | --- |
| Package download | 30 s socket timeout (`DEFAULT_DOWNLOAD_TIMEOUT_SECONDS`); 512 MB size cap (`MAX_ARCHIVE_SIZE_BYTES`); streamed to `.part` and renamed only when complete | None automatic; an archive that fails its SHA-256 check is deleted so the next run re-downloads | `ebuild/packages/fetcher.py` |
| Remote index sync | 10 s (`DEFAULT_NETWORK_TIMEOUT_SECONDS`); 10 MB cap; 24 h cache TTL; offline through `--offline` or `EBUILD_OFFLINE` | Falls back to the cached index when allowed (`is_fallback`) | `ebuild/packages/index_sync.py` |
| Cached repository library builds | 600 s and 1800 s subprocess timeouts | None | `ebuild/cli/commands.py` (`_cached_repo_libraries`) |
| `ebuild sim` | `--timeout`, default 10 s | None | `ebuild/cli/golden_path.py` |
| `ebuild qemu` | `--timeout`, default 60 s; output captured on timeout is kept | None | `ebuild/cli/integration.py`; `tests/unit/test_qemu_timeout_output.py` |
| Optional LLM requests | 120 s client default; 3 s availability probe | None | `ebuild/eos_ai/llm_integration.py` |
| Native builds (`build`, `firmware`, `system`) and flashing | No timeout set by ebuild | None | `ebuild/build/dispatch.py`, `ebuild/firmware/firmware.py`, `ebuild/firmware/flash.py` |

## Pass, fail and not run

ADR-208 decision 3: an unexpected timeout, a missing tool, an unavailable, skipped, stale, incomplete or inconclusive result is never a pass, and a stub is never a pass. How ebuild classifies results today:

| Command or lane | Pass | Fail | Not run or refused |
| --- | --- | --- | --- |
| `ebuild test` | Runner exits 0 and executed at least one test | Runner fails, or ran zero tests (`_ran_no_tests`; `tests/unit/test_empty_test_run_is_not_a_pass.py`) | No runner detected: exit 1; counts are reported only when the runner printed them |
| `ebuild sim --expect RE` | Regex appears in guest output | Regex never appears before timeout or EOF | Missing tool, unknown board or missing `sim.yaml`: `SimError`, exit 1 |
| `ebuild sim` (no `--expect`) | Guest printed at least one line and did not exit non-zero, including when stopped at the timeout | Guest exited non-zero, or printed nothing | As above |
| `ebuild qemu` | Both markers `EoS booted successfully` and `TEST_PASSED=true` present, no kernel panic | Any marker missing or a panic | QEMU binary missing: exit 1 |
| `ebuild receipts validate` | Recomputed V0-V4 all `PASS` for the pinned bundle | Any of `FAIL`, `WARNING`, `NOT_RUN`, `BLOCKED`, `INCONCLUSIVE`, or any digest or pin mismatch | n/a: denial is the default |
| `HardwareGenerationGate.authorize_and_generate` | Verified PASS receipt; callback then runs | `GenerationDenied` before the callback | n/a |
| `ebuild quantize` | n/a | n/a | Always exit 2, nothing written ([`docs/quantize-fail-closed.md`](../quantize-fail-closed.md)) |
| `ebuild sdk` | Target has a cross toolchain | Fallback target: exit 1 | n/a |
| `ebuild doctor` | No check `missing` | Any check `missing` | `warn` is reported but not a failure |
| `ci.yml` job `ci-gate` | Every needed job `success` | Any other result, `skipped` included | n/a |
| `nightly.yml` jobs `board-matrix` and `lockfile-check` | Print a success line after `interpret_text` or a registry scan | Python exception | `lockfile-check` scans `recipes`, a directory that does not exist at the repository root, so it can report success after finding no recipe |
| `simulation-test.yml` | Prints a skip message | n/a | EoSim steps are commented out ([ebuild#591](https://github.com/embeddedos-org/ebuild/issues/591)) |

```mermaid
flowchart TD
  RUN["Command or CI lane runs"] --> TOOL{"Required tool present?"}
  TOOL -->|"no"| REFUSE["Exit 1 with fix hint: not a pass"]
  TOOL -->|"yes"| EXEC["Execute native step"]
  EXEC --> EXIT{"Native exit status 0?"}
  EXIT -->|"no"| FAIL["Fail: exit 1, diagnostics replayed"]
  EXIT -->|"yes"| WORK{"Work actually observed? tests counted, marker matched, receipt recomputed"}
  WORK -->|"no"| FAIL
  WORK -->|"yes"| PASS["Pass: exit 0"]
  EXEC --> TO{"Timeout reached?"}
  TO -->|"sim --expect not matched, qemu markers missing"| FAIL
  TO -->|"sim without --expect, output seen"| AMBIG["Reported as success today; ADR-208 target: classify expected vs unexpected"]
```

## Recovery and rollback

- **Downloads** are atomic (rename after completion), so an interrupted fetch leaves no archive that satisfies the cache (`ebuild/packages/fetcher.py`).
- **Package builds** mark success with a `.built` file only after the build completes (`ebuild/packages/cache.py`); a failed build leaves no marker and is rebuilt.
- **Concurrent package builds** stop scheduling dependants of a failed node and report skips and failures (`ebuild/core/scheduler.py`; `tests/unit/test_scheduler.py`).
- **Model registry writes** go to a temporary file first (`_save_models` in `ebuild/cli/commands.py`).
- **Protected generation** authorizes before the callback, so a denial creates no output (`ebuild/eos_ai/hardware_gate.py`).
- **Release publishing** refuses to publish when no wheel was staged (`release.yml` job `pypi`, step "Stage dist"; `tests/unit/test_release_workflow.py`).
- There is no rollback for device programming (`ebuild flash`) or for files written by generators; the design treats physical programming as a separate explicit transaction (architecture.md §3.3).

## Logging

- Console logging through `ebuild/cli/logger.py` (`info`, `success`, `warning`, `error`, `step`, `header`, `debug` with `-v`, `build_status`), with colour when the terminal supports it (`_supports_color`).
- Log files: per-package `build.log` (`ebuild/packages/cache.py`), `_build/sim/sim.log` (`ebuild/cli/golden_path.py`), `boot-<arch>.log` (`ebuild/cli/integration.py`).
- Machine-readable output: `doctor --json` and `search --json` (`ebuild/cli/commands.py`). There is no structured log or event stream.

## Current state

ebuild has a consistent "fail loudly" pattern: many recent changes replace silent success with explicit failure, and tests lock those cases in (for example `tests/unit/test_empty_test_run_is_not_a_pass.py`, `tests/unit/test_release_workflow.py`, `tests/unit/test_qemu_timeout_output.py`). The hardware gate already has a typed verdict vocabulary and stable denial codes. Other results are not typed: no command distinguishes native exit status, execution completeness, expected versus unexpected timeout or required versus advisory in a record, as ADR-208 decision 2 asks. Exit codes are not namespaced (EC17). Two scheduled CI jobs and one push-triggered workflow can report success without doing their nominal work (table above).

## Target state (v10.2.1)

- **ADR-208 and EI04.** Every result records native exit status, completeness, expected or unexpected timeout and one of pass, fail, blocked, not run, unsupported or cancelled; an unexpected timeout returns non-pass; `ebuild sim` results are labelled as QEMU stand-in results and are not EoSim evidence.
- **EI28.** No scaffold, adapter or CI job returns success without doing the work; placeholder and all-skipped suites are reported as not run.
- **EB:B07 and EC05.** Task records carry timeout, cancellation and native result; a task whose prerequisite fails is blocked, never promoted; cancellation terminates descendants and collects diagnostics; side-effect tasks are reconciled, not falsely rolled back.
- **EB:B04.** Actionable missing-tool diagnostics for every adapter; a missing prerequisite is never reported as success.
- **EC17.** Stable namespaced status and error codes with unknown-code handling and retryability (contract home is OD-4); the EC03 denial codes are a candidate namespace.
- **EI18.** Required jobs use no `continue-on-error` and no `|| true`.

## Gaps

| Gap | Evidence | Tracked by |
| --- | --- | --- |
| `ebuild sim` without `--expect` reports success when the run is stopped at the timeout after any output; the result does not say whether the timeout was expected | `ebuild/cli/golden_path.py` (`sim`: "stopped after Ns" success path); ADR-208 decisions 2 and 3 | EI04 ([EoSim#191](https://github.com/embeddedos-org/EoSim/issues/191)) |
| Results are console output, not typed receipts with the ADR-208 fields | `ebuild/cli/commands.py` (`test`), `ebuild/cli/golden_path.py` | EI04, EI22 ([ebuild#572](https://github.com/embeddedos-org/ebuild/issues/572)) |
| `simulation-test.yml` has its EoSim steps commented out and prints a skip message, so the job reports success without running a simulation | `.github/workflows/simulation-test.yml` (step echoing "Skipping simulation tests.") | [ebuild#591](https://github.com/embeddedos-org/ebuild/issues/591) |
| `nightly.yml` `board-matrix` prints "validated" after a text interpretation, and `lockfile-check` scans a `recipes` directory that does not exist at the root | `.github/workflows/nightly.yml`; `ls recipes` fails at d30ae52 | EI28 ([.github#61](https://github.com/embeddedos-org/.github/issues/61)) |
| A step inside the required `ci.yml` job `test` uses `continue-on-error` (performance benchmarks) | `.github/workflows/ci.yml` step "Run performance benchmarks" | EI18 ([.github#58](https://github.com/embeddedos-org/.github/issues/58)) |
| `nightly.yml` QEMU tests use `continue-on-error` | `.github/workflows/nightly.yml` job `qemu-smoke` | EI18 |
| `Dockerfile` install steps end in `\|\| true` and reference `requirements*.txt`, which does not exist at the root, so an image can build with nothing installed | `Dockerfile`; `ls requirements*.txt` fails at d30ae52 | [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) |
| No namespaced status and error codes | Exit codes 0, 1, 2 only (table above) | EI02 ([embeddedos-stack#67](https://github.com/embeddedos-org/embeddedos-stack/issues/67)) |
| Native builds and flashing have no timeout or cancellation contract | `ebuild/build/dispatch.py`, `ebuild/firmware/firmware.py`, `ebuild/firmware/flash.py` call `subprocess` without a timeout | EB:B07 ([ebuild#562](https://github.com/embeddedos-org/ebuild/issues/562)) |
| `ebuild receipts validate` reports free-text reasons while the gate reports stable codes | `ebuild/validation/receipts.py`; `ebuild/eos_ai/hardware_verifier.py` | [ebuild#590](https://github.com/embeddedos-org/ebuild/issues/590) |
