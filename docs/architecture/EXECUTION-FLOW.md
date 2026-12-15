# ebuild: Execution flow

- Status: Proposed
- Last verified against: master at d30ae52
- Organisation design: EoS v10.2.1 (`.github/docs/ecosystem/`)

This file is seeded by [architecture.md §3](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/architecture.md#3-engineering-plane-ebuild-and-eostudio) (adoption map).

## Entry points

| Entry point | Definition | Notes |
| --- | --- | --- |
| `ebuild` console script | `pyproject.toml` `[project.scripts] ebuild = "ebuild.cli.commands:cli"` | Click group `cli` in `ebuild/cli/commands.py`; `--version`, `-v/--verbose` |
| `python -m ebuild` | `ebuild/__main__.py` imports the same `cli` | Same command set; registration of integration and golden-path commands happens at import of `ebuild/cli/commands.py` |
| Library calls | `ebuild.eos_ai.hardware_gate.HardwareGenerationGate`, `ebuild.validation.receipts.validate_receipts`, `ebuild.core.config.load_config` | Used by tests and documented in `README.md` |
| Installer | `install.sh`, `install.bat` | Put `ebuild` on PATH |
| Container | `Dockerfile` stages `test-runner` (pytest) and `production` (`python3 -m ebuild`) | Not built in CI |
| Top-level CMake | `CMakeLists.txt` | Builds vendored `core/eos`, `core/eboot` and optional `layers/*` (`EOS_WITH_*`) |

Commands grouped by the engineering plane they serve (current code, target plane):

| Plane | Commands |
| --- | --- |
| EP0 experience | `doctor`, `info`, `--version` |
| EP1 intent | `new`, `init`, `analyze`, `generate-board`, `generate-boot`, `generate-project` |
| EP2 planning | `configure`, `add`, `install`, `list-packages`, `search`, `update-index`, `setup`, `repos`, `receipts validate` |
| EP3 and EP4 execution and backends | `build`, `clean`, `firmware`, `system`, `integration`, `pipeline`, `sdk` |
| EP5 verification | `test`, `sim`, `qemu`, `platforms list` |
| EP6 delivery | `package`, `package-deliverable` |
| Assigned elsewhere by EI21 | `flash`, `monitor` (device programming owner), `model`, `models`, `quantize` (eAI), `integration`, `repos` (embeddedos-stack), `system` |

## Main sequence diagrams

### Native build (`ebuild build`)

```mermaid
sequenceDiagram
  participant U as Developer
  participant C as cli/commands.py build
  participant CFG as core/config.py
  participant D as build/dispatch.py
  participant G as core/graph.py + scheduler.py
  participant P as packages/*
  participant N as ninja_backend.py + ninja
  U->>C: ebuild build [--backend] [--board] [-j N]
  C->>CFG: load_config(build.yaml)
  CFG-->>C: ProjectConfig or ConfigError
  alt backend is not ninja, or no targets
    C->>D: BackendDispatcher.configure / build
    D-->>C: native exit status
  else ninja path
    C->>G: build_dependency_graph(targets)
    C->>P: install packages (resolve, fetch + SHA-256, build) via run_graph
    P-->>C: include and lib paths
    C->>N: generate build.ninja, compile_commands.json
    C->>N: run ninja -f build.ninja
    N-->>C: exit status and diagnostics
  end
  C-->>U: success, or error and exit 1
```

### QEMU stand-in simulation (`ebuild sim`)

```mermaid
sequenceDiagram
  participant U as Developer
  participant S as cli/golden_path.py sim
  participant E as eos checkout (ebuild setup)
  participant Q as qemu-system-arm
  U->>S: ebuild sim [--platform] [--expect REGEX] [--timeout 10]
  S->>S: map board to qemu_cortex_m3 or qemu_cortex_m33
  S->>E: load sim target spec
  S->>S: require arm-none-eabi-gcc and QEMU (SimError if missing)
  S->>S: build_sim_image
  S->>Q: run ELF, read output until match, EOF or timeout
  Q-->>S: guest lines
  S->>S: write _build/sim/sim.log
  S-->>U: pass or SimError (exit 1)
```

### Receipt check (`ebuild receipts validate`)

```mermaid
sequenceDiagram
  participant U as Developer or CI
  participant R as receipts validate
  participant V as validation/receipts.py
  U->>R: receipt path, bundle dir, pin (commit, contract version, schema digest, bundle digest)
  R->>V: validate_receipts(receipt, bundle, pin)
  V->>V: recompute bundle digests from disk, then gate results V0-V4
  V-->>R: ReceiptVerdict(authorized, reasons, product_id)
  alt authorized
    R-->>U: "AUTHORIZED product gates V0-V4 PASS", exit 0
  else denied
    R-->>U: each denial reason, exit 1
  end
```

## Build, test and release flow through the workflows

The organisation allowlist names `ci.yml`, `pr-policy.yml`, `codeql.yml`, `scorecard.yml`, `scheduled.yml`, `release.yml` and `docs.yml` (EI06). ebuild has 15 workflow files at d30ae52:

| Workflow | Triggers | What it does | On allowlist |
| --- | --- | --- | --- |
| `ci.yml` | push to `master` and tags `v*`; pull request | Job `test` (ruff, yamllint, mypy, pytest on 3 OS x Python 3.11-3.13), job `build` (wheel), job `release` (GitHub release on tag), job `ci-gate` (fails on any non-success need) | Yes |
| `codeql.yml` | push, pull request, weekly | CodeQL analysis | Yes |
| `scorecard.yml` | weekly, push | OSSF Scorecard | Yes |
| `release.yml` | tags `v*.*.*`, `v*.*.*-*`; manual | `validate`, `cibuildwheel`, `cross-compile`, `pypi` (tag push only), `release` (checksums, SBOMs, cosign signatures, GitHub release; tag push only) | Yes |
| `nightly.yml` | daily, manual | Full test suite, board matrix, QEMU tests, SBOM validation, lock file check | No |
| `weekly.yml` | weekly, manual | flake8 and pytest; report | No |
| `eosim-sanity.yml` | pull request (path-filtered), daily, manual | Installs EoSim at `EOSIM_REF`; registry check; golden path `setup`, `init`, `sim --expect` | No |
| `simulation-test.yml` | push, pull request, daily, manual | EoSim steps are commented out; the job prints a skip message | No |
| `vendor-drift.yml` | push, pull request on `core/**`, weekly, manual | `scripts/check_vendor_drift.py` | No |
| `linked-issue.yml` | pull request | Calls the `.github` linked-issue policy reusable workflow; `linked-issue-gate` | No |
| `auto-assign.yml` | pull request | Assigns the PR | No |
| `sync-release-branch.yml` | release tags | Moves the `release` branch to the tagged commit | No |
| `deploy-pages.yml` | push to `master` under `docs/site/`, manual | GitHub Pages product page | No |
| `book-build.yml` | push, tags, pull request, release, manual | Book PDF | No |
| `video-build.yml` | push, release, manual | Promotional video | No |

```mermaid
flowchart LR
  PR["Pull request"] --> CI["ci.yml: test matrix, build, ci-gate"]
  PR --> CQ["codeql.yml"]
  PR --> LI["linked-issue.yml"]
  PR --> ES["eosim-sanity.yml"]
  M["Merge to master"] --> CI
  TAG["Tag vX.Y.Z"] --> CIREL["ci.yml job release"]
  TAG --> REL["release.yml: validate, wheels, cross-compile"]
  REL --> PYPI["pypi job (tag push only)"]
  PYPI --> GHREL["release job: SHA256SUMS, SBOMs, cosign, GitHub release"]
  TAG --> SYNC["sync-release-branch.yml"]
  CRON["Schedules"] --> NIGHT["nightly.yml, weekly.yml, vendor-drift.yml, scorecard.yml"]
```

**Release outcomes.** `gh run list --workflow release.yml --limit 30` (2026-12-15) returns 26 failure, 3 cancelled and 1 success; the runs for tags v3.0.0 and v3.0.1 concluded failure, and `gh release list` shows no release for them. The latest GitHub release is v1.6.0, whose only asset is a promotional video. This matches EBUILD-002. The `release.yml` structure is checked by `tests/unit/test_release_workflow.py` (tag patterns, no publishing from a manual run, no empty `dist/`); no step compares the tag with the `pyproject.toml` version.

## Place in the end-to-end flow

| Stage | ebuild role today | Target (v10.2.1) |
| --- | --- | --- |
| 1 Intent and discovery | `new`, `init`, `analyze`, `doctor --json` | Journey A `detect`, `import --dry-run/--apply`, `doctor --target` (EB:B04); registry (EB:B06) |
| 2 Engineering plan | `configure`, `install`, `ebuild.lock`, in-process graph | Envelope and one lock (EB:B03); immutable plan (EB:B07, EC05) |
| 3 Hardware design and validation | `HardwareGenerationGate` library and `receipts validate` | Gate on every protected entry point and cache restore (EB:B02a); rights and scope (EB:B02b, EI03) |
| 4 Native build | Dispatcher, Ninja backend, `firmware`, `system` | `BackendAdapter` and a real pinned `west build` fixture (EB:B05, EI22) |
| 5 Verification | `test`, `sim` (QEMU stand-in), `qemu` | ebuild-to-EoSim connector; EoSim receipts (EI22, EI04, EB:B11) |
| 7 Release | `ci.yml` job `release`, `release.yml` | One tag-triggered `release.yml` with tag-equals-version, dry run, publishing only from green (EI06); signed evidence lanes (EB:B13) |
| 8 Factory and provisioning | `ebuild flash` is one of three programming paths | One programming owner (EI21); programming controls (EI10) |

ES01 (host C) and ES02 (virtual external MCU) of the EnviroSense walk-through start from ebuild (EB:B01, EB:B04, EB:B05, EI22).

## Current state

- All commands run in one Python process; native tools run as subprocesses. Package builds can run concurrently with `-j` through `ebuild/core/scheduler.py`.
- CI runs the whole `tests/` tree on nine OS and Python legs and gates on a single `CI Gate` job (`ci.yml`). Coverage is uploaded to Codecov; this document makes no coverage claim.
- Two jobs can create a GitHub release for the same tag: `ci.yml` job `release` and `release.yml` job `release`.
- Eleven of the fifteen workflow files are outside the allowlist; consolidation is tracked in [ebuild#536](https://github.com/embeddedos-org/ebuild/issues/536).

## Target state (v10.2.1)

- **EI06.** One tag-triggered `release.yml` with a tag-equals-version check, a dry run and publishing only from a green run; the duplicate release job removed from `ci.yml`; workflows folded into the allowlisted file names; release of the host and native fixture without CAD, cloud, EoS OS, enclosure or model.
- **EB:B13.** Signing and evidence lanes only in the allowlisted `release.yml`, `scheduled.yml` or `ci.yml`, under the `.github` reusable-workflow-guard and approval gate; reuse `reusable-sbom` and `reusable-kev-scan`.
- **EB:B04, EB:B05, EB:B07.** Detection and doctor fixtures, native parity fixtures (CMake and Make first) and DAG tests run as `ci.yml` jobs (jobs to be named).
- **EI22.** A real `west build` job in an allowlisted workflow builds the ES02 fixture from pinned sources and hands the image to EoSim for a real QEMU or Renode boot.
- **EI11a, EB:B14.** Developer pilots start only after the EI06 release candidate.

## Gaps

| Gap | Evidence | Tracked by |
| --- | --- | --- |
| No green tag release; v3.0.0 and v3.0.1 release runs failed; not on PyPI | `gh run list --workflow release.yml`; PyPI JSON API 404 | EI06 ([ebuild#569](https://github.com/embeddedos-org/ebuild/issues/569)) |
| No tag-equals-version check in `release.yml` | `.github/workflows/release.yml` (tag is parsed in `cross-compile` and `release`, never compared with `pyproject.toml`) | EI06 |
| Duplicate release job in `ci.yml` alongside `release.yml` | `.github/workflows/ci.yml` job `release` | EI06 |
| Eleven workflow files outside the allowlist | `.github/workflows/` listing (table above) | EI06, [ebuild#536](https://github.com/embeddedos-org/ebuild/issues/536) |
| No workflow calls the `.github` reusable-workflow-guard or approval gate | `rg reusable- .github/workflows` matches only a comment in `linked-issue.yml` | EB:B13 ([ebuild#563](https://github.com/embeddedos-org/ebuild/issues/563)), [ebuild#536](https://github.com/embeddedos-org/ebuild/issues/536) |
| No real pinned `west build` job and no ebuild-to-EoSim connector | `rg "west build" .github/workflows` returns nothing; `ebuild/cli/golden_path.py` runs QEMU directly | EI22 ([ebuild#572](https://github.com/embeddedos-org/ebuild/issues/572)) |
| A GitHub release is titled "Production Ready" | `gh release list`: "ebuild v1.4.0 — Production Ready" | EI16 ([.github#57](https://github.com/embeddedos-org/.github/issues/57)) |
| Journey A commands absent from the CLI | `ebuild --help` at d30ae52 | EB:B04 ([ebuild#559](https://github.com/embeddedos-org/ebuild/issues/559)) |
