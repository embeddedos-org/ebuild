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
| Top-level CMake | `CMakeLists.txt` | Builds sibling, cached or vendored eos and eBoot and optional `layers/*` (`EOS_WITH_*`) |
| Scripts | `scripts/check_vendor_drift.py`, `tools/cad_pipeline.py`, `tools/golden-path-time.py` | Run directly with Python |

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
  participant E as eos checkout (DepsManager)
  participant Q as qemu-system-arm
  U->>S: ebuild sim [--platform] [--expect REGEX] [--timeout 10]
  S->>S: read system.board from eos.yaml, map to qemu_cortex_m3 or qemu_cortex_m33
  S->>E: get_repo_path("eos"), load sim/target/sim.yaml (schema 1)
  S->>S: require arm-none-eabi-gcc and QEMU (SimError if missing)
  S->>S: build_sim_image (spec sources + first executable target)
  S->>Q: qemu -M machine, run ELF, read output until match, EOF or timeout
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

### Hardware pipeline (`ebuild pipeline --board B --hardware F`)

`_run_pipeline_steps` in `ebuild/cli/commands.py` logs six numbered steps; `_run_cmake_build` and `_generate_image` follow. No step calls `HardwareGenerationGate` (EB:B02a seed inventory names `pipeline --hardware`).

```mermaid
sequenceDiagram
  participant U as Developer
  participant P as pipeline
  participant A as EosHardwareAnalyzer
  participant G as EosConfigGenerator + EosBootIntegrator
  participant S as sdk_generator
  participant B as CMake build
  participant I as RootfsBuilder + ImageBuilder
  U->>P: ebuild pipeline --board stm32f4 --hardware board.kicad_sch
  P->>A: [1/6] interpret_file or interpret_text
  A-->>P: HardwareProfile
  P->>G: [2/6] board.yaml, boot.yaml, build.yaml, eos_product_config.h
  P->>G: [3/6] eBoot flash layout, linker, pack script, CMake defs
  P->>S: [4/6] generate_sdk_from_profile
  P->>P: [5/6] copy headers to the build include path
  P->>B: _run_cmake_build
  P->>I: _generate_image: rootfs, tar image
  P-->>U: outputs, or error and exit 1
```

### Firmware image and bench programming (`ebuild package`, `ebuild flash`)

```mermaid
sequenceDiagram
  participant U as Developer
  participant K as package
  participant W as efwtool (eFirmware checkout)
  participant F as flash
  participant T as vendor tool (openocd, pyocd, nrfjprog, esptool, st-flash)
  U->>K: ebuild package [--load] [--entry] [--output]
  K->>W: find_efwtool, then pack(artifact, output)
  K->>W: verify(output)
  W-->>K: verdict text or FirmwareImageError
  U->>F: ebuild flash --tool T --target X IMAGE
  F->>T: tool argv (FLASH_TOOLS) plus EBUILD_FLASH_RUNNER_ARGS
  T-->>F: exit status
  F-->>U: success, or FlashError and exit 1
```

### Project tests (`ebuild test`)

`_resolve_test_runner` picks, in order: `ctest` (CMake with tests), `pytest` (a `tests/` directory or pytest config), `cargo test` (`Cargo.toml`), `meson test` (`meson-info` in the build directory), `make test` (a Makefile with a `test` target); `--runner` overrides. `_ran_no_tests` turns a zero-test run into a failure (`tests/unit/test_empty_test_run_is_not_a_pass.py`).

## Build, test and release flow through the workflows

The organisation allowlist names `ci.yml`, `pr-policy.yml`, `codeql.yml`, `scorecard.yml`, `scheduled.yml`, `release.yml` and `docs.yml` (EI06). ebuild has 15 workflow files at d30ae52:

| Workflow | Triggers | Jobs and what they run | On allowlist |
| --- | --- | --- | --- |
| `ci.yml` | push to `master` and tags `v*`; pull request | `test` (ruff, yamllint, mypy excluding `layers/`, `core/`, `promo/`; `python -m pytest tests/` with coverage; benchmarks; 3 OS x Python 3.11-3.13), `build` (wheel, artifact `ebuild-wheel`), `release` (GitHub release on tag), `ci-gate` ("CI Gate": fails on any non-success need) | Yes |
| `codeql.yml` | push, pull request, weekly | `analyze` (CodeQL init, autobuild, analyze) | Yes |
| `scorecard.yml` | weekly, push, manual | `analysis` (OSSF Scorecard, SARIF upload) | Yes |
| `release.yml` | tags `v*.*.*`, `v*.*.*-*`; manual | `validate` (pytest), `cibuildwheel` (`cibuildwheel==2.21.3`, cp310-cp312), `cross-compile` (aarch64, arm, riscv64), `pypi` (tag push only, OIDC), `release` (SHA256SUMS, CycloneDX and SPDX SBOMs, `cosign sign-blob` keyless, GitHub release; tag push only) | Yes |
| `nightly.yml` | daily, manual | `full-test-suite` (`-m "not qemu"`), `board-matrix` (nine boards through `EosHardwareAnalyzer.interpret_text`), `qemu-smoke` (`-m "qemu"`), `sbom-validation` (`bomFormat` check of `sbom.json`), `lockfile-check` (registry scan) | No |
| `weekly.yml` | weekly, manual | `superbuild` (flake8, pytest), `report` | No |
| `eosim-sanity.yml` | pull request (path-filtered), daily, manual | `install-validate` (EoSim at `EOSIM_REF` v3.0.2 plus ebuild; registry check), `golden-path` (`ebuild setup`, `ebuild init my-blink --template rtos --target stm32f4`, `ebuild sim --expect 'id=3 value=40' --timeout 60`), `sanity-gate` | No |
| `simulation-test.yml` | push, pull request, daily, manual | `simulate`, `cross-platform`, `sanity-gate`; EoSim steps are commented out and the job prints a skip message | No |
| `vendor-drift.yml` | push, pull request on `core/**`, weekly, manual | `drift` (`scripts/check_vendor_drift.py --list`) | No |
| `linked-issue.yml` | pull request | `policy` (organisation reusable workflow at a pinned commit), `linked-issue-gate` | No |
| `auto-assign.yml` | pull request | `assign` | No |
| `sync-release-branch.yml` | release tags | `sync` (moves the `release` branch to the tagged commit) | No |
| `deploy-pages.yml` | push to `master` under `docs/site/`, manual | `deploy` (GitHub Pages) | No |
| `book-build.yml` | push, tags, pull request, release, manual | `validate`, `build-pdf` (pandoc 3.6.1, Eisvogel 3.4.0), `attach-to-release`, `dev-release`, `summary` | No |
| `video-build.yml` | push, release, manual | `render-video` (manim 0.18.1) | No |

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
| 4 Native build | Dispatcher, Ninja backend, `firmware`, `system`, `package` | `BackendAdapter` and a real pinned `west build` fixture (EB:B05, EI22) |
| 5 Verification | `test`, `sim` (QEMU stand-in), `qemu` | ebuild-to-EoSim connector; EoSim receipts (EI22, EI04, EB:B11) |
| 6 Composition | Not consumed | Project lock references the `stack.lock` digest (EB:B03, EC08) |
| 7 Release | `ci.yml` job `release`, `release.yml` | One tag-triggered `release.yml` with tag-equals-version, dry run, publishing only from green (EI06); signed evidence lanes and flow F24 intake (EB:B13) |
| 8 Factory and provisioning | `ebuild flash` is one of three programming paths | One programming owner (EI21); programming controls (EI10) |
| 12 Feedback and change | Issues and the linked-issue policy (`linked-issue.yml`) | ADR ratification records (EI17) and revised plans |

ES01 (host C) and ES02 (virtual external MCU) of the EnviroSense walk-through start from ebuild (EB:B01, EB:B04, EB:B05, EI22). The minimum path for an independent tool release such as ebuild is stages 1, 2, 4, 5, 7 and 12 (end-to-end flow, "Minimum path per release scope").

## Place in the build DAG (diagram 05)

`diagrams/05-build-dag.mmd` orders resolution, pinned inputs, native builds, gate, verification and release. ebuild's current code covers parts of nine of its twelve nodes:

| Node | ebuild code today | Status |
| --- | --- | --- |
| RES "Resolve project + target + exact lock" | `load_config`, `PackageResolver`, `ebuild.lock` (C packages only) | Partial; no component lock (EB:B03) |
| ENV "Pinned host, tools and SDK" | `doctor` checks presence; `sdk` generates a toolchain file | Not implemented as pinned inputs (EB:B07) |
| HSI "Pinned HSI and board bindings" | `eos_ai` generators and `tools/cad_pipeline.py` derive headers and descriptors | Not placed (README gap G-2) |
| FW "Firmware native build" | `FirmwareBuilder` (`west build`, CMake, Make) | Partial; untested end to end (EI22) |
| OS "Linux image, optional profile" | `RootfsBuilder`, `ImageBuilder` | Partial (EB:B15) |
| ML "Model build, optional" | `quantize` refuses (exit 2) | Not implemented; moves under EI21 |
| HGG "Verified V0-V4 bundle + HardwareGenerationGate" | Gate library | Partial; not on the path (EB:B02a) |
| CAD "Approved hardware + enclosure exports" | None | Not applicable (hardware repository, EB:B08, EB:B09) |
| VERIFY "Declared test suites + artifact manifests" | `ebuild test`, `sim`, `qemu` | Partial; no artifact manifest |
| REL "Release candidate + SBOM + provenance" | `release.yml` job `release` for ebuild itself | Partial; no green tag run (EI06) |
| APPROVE, LOCK | None | Not applicable (independent reviewer and signer; embeddedos-stack) |

```mermaid
flowchart LR
  RES["RES: config.py, resolver, ebuild.lock (partial)"] --> HSI["HSI: eos_ai generators (unplaced)"]
  RES --> ENV["ENV: doctor, sdk (not pinned)"]
  HSI --> FW["FW: FirmwareBuilder (partial)"]
  ENV --> FW
  ENV --> OS["OS: rootfs and image (partial)"]
  ENV --> ML["ML: quantize exits 2"]
  HSI --> HGG["HGG: gate library, not on path"]
  FW --> VERIFY["VERIFY: ebuild test, sim, qemu"]
  OS --> VERIFY
  VERIFY --> REL["REL: release.yml (no green tag run)"]
  REL -.->|"target, flow F24"| APPROVE["APPROVE: independent signer (not ebuild)"]
```

## Place in the update and feedback loop (diagram 07)

ebuild appears in two nodes of `diagrams/07-update-feedback.mmd`: PLAN "New immutable plan and lock" (target EB:B03 and EB:B07; today an in-process graph and `ebuild.lock`) and TEST "Build, affected tests and evidence in allowlisted workflows" (today `ci.yml` plus eleven workflow files outside the allowlist; EI06, [ebuild#536](https://github.com/embeddedos-org/ebuild/issues/536)). The remaining nodes (approval, distribution, staging, trial boot, recovery) belong to reviewers, signers, eFirmware and eBoot.

## Place in the qualification lanes (diagram 08)

`diagrams/08-qualification-lanes.mmd` puts ebuild items on the early lane. Every item is proposed; none has evidence recorded.

```mermaid
flowchart LR
  B0["B0: EB:B01 + EB:B03 baseline and schema (ebuild#556, #558)"] --> B2A["B2A: EB:B02a gate coverage (ebuild#156)"]
  B0 --> B1["B1: EB:B04, EB:B05, EB:B07 + EI22 (ebuild#559, #560, #562, #572)"]
  B2A --> B1
  B1 --> REL["REL: EI06 tools release (ebuild#569)"]
  REL --> P11["P11: EI11a developer pilot (ebuild#570)"]
  B2A --> B2B["B2B: EB:B02b rights and scope (ebuild#557)"]
  B2B --> B3["B3: EB:B08 schematic evidence (co-owner)"]
  E0["E0 G0: claims EI16, security track EI15"] --> B0
```

## Current state

- All commands run in one Python process; native tools run as subprocesses. Package builds can run concurrently with `-j` through `ebuild/core/scheduler.py`.
- CI runs the whole `tests/` tree on nine OS and Python legs and gates on a single `CI Gate` job (`ci.yml`). Coverage is uploaded to Codecov; this document makes no coverage claim.
- Two jobs can create a GitHub release for the same tag: `ci.yml` job `release` and `release.yml` job `release`.
- Eleven of the fifteen workflow files are outside the allowlist; consolidation is tracked in [ebuild#536](https://github.com/embeddedos-org/ebuild/issues/536).
- The hardware pipeline runs analyzer, generators, SDK, CMake build and image steps without calling the gate (`ebuild/cli/commands.py` `_run_pipeline_steps`).
- No ebuild item on the diagram 08 early lane has reached evidence.

## Target state (v10.2.1)

- **EI06.** One tag-triggered `release.yml` with a tag-equals-version check, a dry run and publishing only from a green run; the duplicate release job removed from `ci.yml`; workflows folded into the allowlisted file names; release of the host and native fixture without CAD, cloud, EoS OS, enclosure or model.
- **EB:B13.** Signing and evidence lanes only in the allowlisted `release.yml`, `scheduled.yml` or `ci.yml`, under the `.github` reusable-workflow-guard and approval gate; reuse `reusable-sbom` and `reusable-kev-scan`; candidates handed to a separate signer over flow F24.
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
| Build DAG nodes ENV and HSI have no pinned-input implementation | Table above | EB:B07 ([ebuild#562](https://github.com/embeddedos-org/ebuild/issues/562)); HSI placement tracked in [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) (README gap G-2) |
