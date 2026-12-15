# ebuild: Error handling

- Status: Proposed
- Last verified against: master at d30ae52
- Organisation design: EoS v10.2.1 (`.github/docs/ecosystem/`)

## Error model and codes

ebuild reports errors as Python exceptions inside the process and as process exit codes at the CLI boundary. There are no namespaced status codes (EC17 is a target).

**Exception types** (one per module, each a plain `Exception` or `RuntimeError` subclass):

| Area | Exceptions | Path |
| --- | --- | --- |
| Configuration and graph | `ConfigError`, `CycleError`, `SchedulerError` | `ebuild/core/config.py`, `ebuild/core/graph.py`, `ebuild/core/scheduler.py` |
| Backends and toolchains | `UnknownBackendError`, `ToolchainError`, `FootprintError`, `FirmwareImageError` | `ebuild/build/dispatch.py`, `ebuild/build/toolchain.py`, `ebuild/build/footprint.py`, `ebuild/build/firmware_image.py` |
| Packages | `RecipeError`, `ResolveError`, `FetchError`, `BuildError`, `LockfileError`, `IndexSyncError`, `ProfileError` | `ebuild/packages/` |
| Firmware, device, system | `FirmwareError`, `FlashError`, `RootfsError`, `KernelError`, `ImageError` | `ebuild/firmware/`, `ebuild/system/` |
| Simulation | `SimError` (a `click.ClickException`: exit 1, no traceback) | `ebuild/cli/golden_path.py` |
| Hardware authorization | `GenerationDenied` carrying `DenialEvidence`; `ReceiptVerdict.reasons` | `ebuild/eos_ai/hardware_contract.py`, `ebuild/validation/receipts.py` |

**Exit codes** at the CLI boundary:

| Code | Meaning | Where |
| --- | --- | --- |
| 0 | Command completed and, where it verifies something, the check passed | All commands |
| 1 | Failure: build, test, simulation, receipt denial, missing required tool, SDK fallback target | `raise SystemExit(1)` and `ClickException` in `ebuild/cli/commands.py`, `ebuild/cli/integration.py`, `ebuild/cli/golden_path.py` |
| 2 | Command refused: `quantize` (no backend; writes nothing), `model register` with a missing file; Click usage errors | `ebuild/cli/commands.py` (`quantize`, `model register`); Click default |
| 1 from `doctor` | At least one check has status `missing`; `warn` does not fail | `ebuild/system/doctor.py` `exit_code` |

Subprocess failures are reformatted for the user (`_format_subprocess_failure`, `_format_missing_tool` in `ebuild/cli/commands.py`), and Ninja diagnostics are replayed from stdout and stderr when a build fails.

## Timeouts and retries

| Operation | Timeout | Retry | Path |
| --- | --- | --- | --- |
| Package download | 30 s socket timeout; 512 MB size cap; streamed to `.part` and renamed only when complete | None automatic; an archive that fails its SHA-256 check is deleted so the next run re-downloads | `ebuild/packages/fetcher.py` |
| Remote index sync | Network timeout parameter; offline mode through `--offline` or `EBUILD_OFFLINE` | Falls back to the cached index when allowed (`is_fallback`) | `ebuild/packages/index_sync.py` |
| Cached repository library builds | 600 s and 1800 s subprocess timeouts | None | `ebuild/cli/commands.py` (`_cached_repo_libraries`) |
| `ebuild sim` | `--timeout`, default 10 s | None | `ebuild/cli/golden_path.py` |
| `ebuild qemu` | `--timeout`, default 60 s; output captured on timeout is kept | None | `ebuild/cli/integration.py`; `tests/unit/test_qemu_timeout_output.py` |
| Optional LLM requests | Request timeouts in the client | None | `ebuild/eos_ai/llm_integration.py` |
| Native builds (`build`, `firmware`, `system`) | No timeout set by ebuild | None | `ebuild/build/dispatch.py`, `ebuild/firmware/firmware.py` |

## Pass, fail and not run

ADR-208 decision 3: an unexpected timeout, a missing tool, an unavailable, skipped, stale, incomplete or inconclusive result is never a pass, and a stub is never a pass. How ebuild classifies results today:

| Command or lane | Pass | Fail | Not run or refused |
| --- | --- | --- | --- |
| `ebuild test` | Runner exits 0 and executed at least one test | Runner fails, or ran zero tests (`_ran_no_tests`; `tests/unit/test_empty_test_run_is_not_a_pass.py`) | Counts are reported only when the runner printed them |
| `ebuild sim --expect RE` | Regex appears in guest output | Regex never appears before timeout or EOF | Missing tool or unknown board: `SimError`, exit 1 |
| `ebuild sim` (no `--expect`) | Guest printed at least one line and did not exit non-zero, including when stopped at the timeout | Guest exited non-zero, or printed nothing | As above |
| `ebuild qemu` | Both markers `EoS booted successfully` and `TEST_PASSED=true` present, no kernel panic | Any marker missing or a panic | QEMU binary missing: exit 1 |
| `ebuild receipts validate` | Recomputed V0-V4 all `PASS` for the pinned bundle | Any of `FAIL`, `WARNING`, `NOT_RUN`, `BLOCKED`, `INCONCLUSIVE`, or any digest or pin mismatch | n/a: denial is the default |
| `HardwareGenerationGate.authorize_and_generate` | Verified PASS receipt; callback then runs | `GenerationDenied` before the callback | n/a |
| `ebuild quantize` | n/a | n/a | Always exit 2, nothing written ([`docs/quantize-fail-closed.md`](../quantize-fail-closed.md)) |
| `ebuild sdk` | Target has a cross toolchain | Fallback target: exit 1 | n/a |
| `ci.yml` job `ci-gate` | Every needed job `success` | Any other result, `skipped` included | n/a |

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
- **Protected generation** authorizes before the callback, so a denial creates no output (`ebuild/eos_ai/hardware_gate.py`).
- **Release publishing** refuses to publish when no wheel was staged (`release.yml` job `pypi`, step "Stage dist"; `tests/unit/test_release_workflow.py`).
- There is no rollback for device programming (`ebuild flash`) or for files written by generators; the design treats physical programming as a separate explicit transaction (architecture.md §3.3).

## Logging

- Console logging through `ebuild/cli/logger.py` (`info`, `success`, `warning`, `error`, `step`, `header`, `debug` with `-v`), with colour when the terminal supports it.
- Log files: per-package `build.log` (`ebuild/packages/cache.py`), `_build/sim/sim.log` (`ebuild/cli/golden_path.py`), `boot-<arch>.log` (`ebuild/cli/integration.py`).
- Machine-readable output: `doctor --json` only. There is no structured log or event stream.

## Current state

ebuild has a consistent "fail loudly" pattern: many recent changes replace silent success with explicit failure, and tests lock those cases in (for example `tests/unit/test_empty_test_run_is_not_a_pass.py`, `tests/unit/test_release_workflow.py`, `tests/unit/test_qemu_timeout_output.py`). Results are not typed: no command distinguishes native exit status, execution completeness, expected versus unexpected timeout or required versus advisory in a record, as ADR-208 decision 2 asks. Exit codes are not namespaced (EC17).

## Target state (v10.2.1)

- **ADR-208 and EI04.** Every result records native exit status, completeness, expected or unexpected timeout and one of pass, fail, blocked, not run, unsupported or cancelled; an unexpected timeout returns non-pass; `ebuild sim` results are labelled as QEMU stand-in results and are not EoSim evidence.
- **EB:B07 and EC05.** Task records carry timeout, cancellation and native result; a task whose prerequisite fails is blocked, never promoted; cancellation terminates descendants and collects diagnostics; side-effect tasks are reconciled, not falsely rolled back.
- **EB:B04.** Actionable missing-tool diagnostics for every adapter; a missing prerequisite is never reported as success.
- **EC17.** Stable namespaced status and error codes with unknown-code handling and retryability (contract home is OD-4).
- **EI18.** Required jobs use no `continue-on-error` and no `|| true`.

## Gaps

| Gap | Evidence | Tracked by |
| --- | --- | --- |
| `ebuild sim` without `--expect` reports success when the run is stopped at the timeout after any output; the result does not say whether the timeout was expected | `ebuild/cli/golden_path.py` (`sim`: "stopped after Ns" success path); ADR-208 decisions 2 and 3 | EI04 ([EoSim#191](https://github.com/embeddedos-org/EoSim/issues/191)) |
| Results are console output, not typed receipts with the ADR-208 fields | `ebuild/cli/commands.py` (`test`), `ebuild/cli/golden_path.py` | EI04, EI22 ([ebuild#572](https://github.com/embeddedos-org/ebuild/issues/572)) |
| `simulation-test.yml` has its EoSim steps commented out and prints a skip message, so the job reports success without running a simulation | `.github/workflows/simulation-test.yml` (step echoing "Skipping simulation tests.") | [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) |
| A step inside the required `ci.yml` job `test` uses `continue-on-error` (performance benchmarks) | `.github/workflows/ci.yml` step "Run performance benchmarks" | EI18 ([.github#58](https://github.com/embeddedos-org/.github/issues/58)) |
| `nightly.yml` QEMU tests use `continue-on-error` | `.github/workflows/nightly.yml` job `qemu-smoke` | EI18 |
| `Dockerfile` install steps end in `\|\| true` and reference `requirements*.txt`, which does not exist at the root, so an image can build with nothing installed | `Dockerfile`; `ls requirements*.txt` fails at d30ae52 | [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) |
| No namespaced status and error codes | Exit codes 0, 1, 2 only (table above) | EI02 ([embeddedos-stack#67](https://github.com/embeddedos-org/embeddedos-stack/issues/67)) |
| Native builds have no timeout or cancellation contract | `ebuild/build/dispatch.py`, `ebuild/firmware/firmware.py` call `subprocess` without a timeout | EB:B07 ([ebuild#562](https://github.com/embeddedos-org/ebuild/issues/562)) |
