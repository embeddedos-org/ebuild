# ebuild: Architecture document set

- Status: Proposed
- Last verified against: master at d30ae52
- Organisation design: EoS v10.2.1 (`.github/docs/ecosystem/`)

This directory is the architecture document set for ebuild, written to the organisation [architecture template](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/architecture-template.md). The [adoption map](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/adoption-map.md) assigns ebuild the **full set**, and says that [architecture.md §3](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/architecture.md#3-engineering-plane-ebuild-and-eostudio) seeds [COMPONENT-DESIGN.md](COMPONENT-DESIGN.md) and [EXECUTION-FLOW.md](EXECUTION-FLOW.md).

Every "Current state" section describes only what `master` holds at commit d30ae52 and cites repository paths. Every "Target state (v10.2.1)" section describes what the organisation design asks of ebuild and cites the ADR, contract (EC), backlog item (EB:Bnn or EInn) or open decision (OD-n) it comes from. Nothing in this set claims that ebuild is compliant, certified, production ready or released.

## Role in the ecosystem

ebuild is the **engineering control plane**: it spans the seven engineering planes EP0 to EP6 (ADR-201). It is a Python host application (`pyproject.toml`, console script `ebuild = "ebuild.cli.commands:cli"`) that reads `build.yaml` and `eos.yaml`, drives native build tools, builds firmware and Linux images, scaffolds projects and hosts the consumer side of the hardware validation contract (`HardwareGenerationGate`, EC03). It never runs on a deployed device; engineering planes are not runtime layers L1 to L10 (ADR-201). It runs in trust zone Z5 (engineering, CI and simulation, ADR-207).

In the [end-to-end flow](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/end-to-end-flow.md) ebuild owns or co-owns stages 1 (intent and discovery), 2 (engineering plan), 3 (protected generation, as gate consumer), 4 (native build), 5 (test orchestration) and 7 (release candidate preparation). Stage 8 names `ebuild flash` as one of three device-programming paths whose single owner is decided under EI21. In the [component catalog](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/baseline/component-catalog.md) it is an implementation home of the "Build/SDK/CI" cluster and of service family F (developer infrastructure).

```mermaid
flowchart LR
  user["Developer or CI lane"] --> ebuild["ebuild CLI (EP0-EP6, zone Z5)"]
  studio["EoStudio (ebuild_backend.py)"] --> ebuild
  hw["ePhysicalAI-PCB-Hardware-Designs (V0-V4 receipts, EC03)"] --> ebuild
  stack["embeddedos-stack (stack.lock, EC08)"] -.->|"target, not consumed today"| ebuild
  ebuild --> native["Native tools: CMake, Make, Meson, Cargo, Kbuild, west, Ninja"]
  ebuild --> sim["QEMU stand-in today; EoSim target (EI22)"]
  ebuild --> rel["Release candidate (EP6, flow F24)"]
  rel --> signer["Independent reviewer and signer (ADR-205)"]
```

## Audited maturity

**Beta** (Phase 1 audit, 2026-12-15, as printed in the adoption map). The adoption map prints two audit IDs for ebuild: EBUILD-001 (unsupported compliance claims, EI16) and EBUILD-002 (no green release whose tag equals the package version, EI06). ADR-208 proposes a maturity floor under which Beta needs a signed release; ebuild has none today (see [EXECUTION-FLOW.md](EXECUTION-FLOW.md)).

## Document index

| File | Content |
| --- | --- |
| [SYSTEM-OVERVIEW.md](SYSTEM-OVERVIEW.md) | Purpose, scope, repository layout, context diagram, build and distribution targets |
| [COMPONENT-DESIGN.md](COMPONENT-DESIGN.md) | One subsection per subsystem (32), CLI commands, public interfaces, extension points, EP0-EP6 mapping |
| [DATA-FLOW.md](DATA-FLOW.md) | `build.yaml`, `eos.yaml`, `ebuild.lock`, recipes, receipts, caches, evidence records, flow-matrix rows |
| [DEPENDENCY-GRAPH.md](DEPENDENCY-GRAPH.md) | Python, native and CI dependencies with pins, vendored `core/` and `layers/`, organisation repositories, licences |
| [EXECUTION-FLOW.md](EXECUTION-FLOW.md) | Entry points, sequences, workflows and jobs, end-to-end stages, build DAG, update loop and qualification lanes |
| [ERROR-HANDLING.md](ERROR-HANDLING.md) | Exception types, exit codes, denial codes, timeouts, pass, fail and not-run semantics (ADR-208), logging |
| [SECURITY-ARCHITECTURE.md](SECURITY-ARCHITECTURE.md) | Assets, zones (ADR-207), forbidden flows, signing (ADR-205), supply-chain controls |

### Subsystem coverage

Coverage audit from `git ls-files` at d30ae52: 33 top-level subsystems (the Python package `ebuild/` is split one level deeper because it holds independent parts). The first edition of this set described 26 of them; this edition gives every one a subsection in COMPONENT-DESIGN.md (the repository policy and contributor files were added during independent review).

| Subsystem | Path | Where described | Status |
| --- | --- | --- | --- |
| CLI | `ebuild/cli/`, `ebuild/__main__.py` | [COMPONENT-DESIGN.md](COMPONENT-DESIGN.md#cli-ebuildcli), [EXECUTION-FLOW.md](EXECUTION-FLOW.md) | Described |
| Project configuration | `ebuild/core/config.py` | COMPONENT-DESIGN, [DATA-FLOW.md](DATA-FLOW.md) | Described |
| Dependency graph and scheduler | `ebuild/core/graph.py`, `ebuild/core/scheduler.py` | COMPONENT-DESIGN | Described |
| Build backends | `ebuild/build/` (dispatch, Ninja, toolchain) | COMPONENT-DESIGN, EXECUTION-FLOW | Described |
| Firmware image and footprint | `ebuild/build/firmware_image.py`, `ebuild/build/footprint.py` | COMPONENT-DESIGN, DATA-FLOW | Described; EC16 placement gap |
| Package system | `ebuild/packages/` | COMPONENT-DESIGN, DATA-FLOW | Described |
| Shipped recipes | `ebuild/recipes/` | COMPONENT-DESIGN, [DEPENDENCY-GRAPH.md](DEPENDENCY-GRAPH.md) | Described |
| Repository cache | `ebuild/deps/` | COMPONENT-DESIGN, DEPENDENCY-GRAPH | Described |
| Firmware builder and flashing | `ebuild/firmware/` | COMPONENT-DESIGN, [SECURITY-ARCHITECTURE.md](SECURITY-ARCHITECTURE.md) | Described; flow-matrix placement gap |
| Linux system images | `ebuild/system/rootfs.py`, `kernel.py`, `image.py` | COMPONENT-DESIGN | Described |
| Environment doctor | `ebuild/system/doctor.py` | COMPONENT-DESIGN, [ERROR-HANDLING.md](ERROR-HANDLING.md) | Described |
| Hardware analysis and generators | `ebuild/eos_ai/` | COMPONENT-DESIGN, DATA-FLOW | Described; descriptor placement gap |
| Hardware validation gate | `ebuild/eos_ai/hardware_*.py` | COMPONENT-DESIGN, ERROR-HANDLING, SECURITY-ARCHITECTURE | Described |
| Receipt validation command | `ebuild/validation/` | COMPONENT-DESIGN, EXECUTION-FLOW | Described |
| SDK generator and deliverables | `ebuild/sdk_generator.py`, `ebuild/deliverable_packager.py` | COMPONENT-DESIGN | Described |
| Plugins | `ebuild/plugins/` | COMPONENT-DESIGN | Described |
| Hashing | `ebuild/hashing.py` | COMPONENT-DESIGN | Described |
| Project templates | `ebuild/templates/` | COMPONENT-DESIGN | Described |
| Header-only SDK | `sdk/` | COMPONENT-DESIGN | Described; no design home (gap) |
| Vendored eos | `core/eos` | COMPONENT-DESIGN, DEPENDENCY-GRAPH | Described (vendored) |
| Vendored eBoot | `core/eboot` | COMPONENT-DESIGN, DEPENDENCY-GRAPH | Described (vendored) |
| Vendored layers | `layers/eai`, `layers/eni`, `layers/eipc`, `layers/eosuite` | COMPONENT-DESIGN, DEPENDENCY-GRAPH | Described (vendored) |
| Top-level CMake build | `CMakeLists.txt` | COMPONENT-DESIGN, EXECUTION-FLOW | Described |
| Test suites | `tests/`, `tests_backup/`, `run_all_tests.py`, `pytest.ini` | COMPONENT-DESIGN, ERROR-HANDLING | Described (new in this edition) |
| CI and release workflows | `.github/workflows/` | COMPONENT-DESIGN, EXECUTION-FLOW, DEPENDENCY-GRAPH | Described |
| Helper scripts and tools | `scripts/`, `tools/` | COMPONENT-DESIGN | Described |
| Examples | `examples/` | COMPONENT-DESIGN | Described (new in this edition) |
| Hardware intake samples | `hardware/`, `samples/` | COMPONENT-DESIGN | Described (new in this edition); no design home (gap) |
| Documentation | `docs/`, `mkdocs.yml` | COMPONENT-DESIGN, [reconciliation table](#repository-local-adrs-and-design-documents) | Described (new in this edition) |
| Agent and process documents | `.ai/`, `AGENTS.md`, `CLAUDE.md`, `ORCHESTRATION.md`, `MODES.md` and others | COMPONENT-DESIGN | Described (new in this edition); process only |
| Packaging and distribution | `pyproject.toml`, `install.sh`, `install.bat`, `Dockerfile`, `sbom.json`, `CITATION.cff` | COMPONENT-DESIGN, [SYSTEM-OVERVIEW.md](SYSTEM-OVERVIEW.md), DEPENDENCY-GRAPH | Described |
| Promotional media | `promo/`, `docs/videos/`, `docs/site/` | COMPONENT-DESIGN | Described (new in this edition); outside the planes |
| Repository policy and contributor files | `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `SECURITY-STANDARDS.md`, `CODEOWNERS`, `.github/PULL_REQUEST_TEMPLATE.md`, `.gitmessage`, `codecov.yml`, `.coveragerc`, `.yamllint.yml`, `demo.md` | [COMPONENT-DESIGN.md](COMPONENT-DESIGN.md#repository-policy-and-contributor-files), SECURITY-ARCHITECTURE | Described (added in review) |

## Design-flow traceability

One row per design element that names ebuild or that ebuild implements, carries or must deny. Status words follow template rule 8. Flow-matrix rows are written "flow Fnn"; capability-register entries are written by their bare register ID (for example register F05 is the SBOM manager, not flow F05). Register owners were checked against `capability-register.json` (owner text containing "ebuild") and against the [crosswalk](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/crosswalk.md).

| Design element | Kind | ebuild role | Status | Evidence or reason |
| --- | --- | --- | --- | --- |
| Build/SDK/CI | Catalog cluster | Implementation home with `.github` and EoStudio | Partial | Build, test and SDK generation exist (`ebuild/build/`, `ebuild/cli/commands.py` `test`, `ebuild/sdk_generator.py`, `.github/workflows/ci.yml`); the acceptance "native parity, protected signing and reproducibility" has no fixture yet (EB:B05, EB:B13, EB:B07); bindings are not generated (register V1039) |
| Simulation/HIL | Catalog cluster | Participant (test orchestration) | Partial | `ebuild sim` is a QEMU stand-in and `platforms list` reads EoSim's registry (`ebuild/cli/golden_path.py`); no HIL and no EoSim receipt path (EI22, EB:B11) |
| Firmware/OTA/flashing | Catalog cluster | Participant, not owner | Partial | `ebuild package` produces `.efw` through eFirmware `efwtool` (`ebuild/build/firmware_image.py`); `ebuild flash` wraps vendor tools (`ebuild/firmware/flash.py`); programming owner is EI21 |
| Board, memory, storage | Catalog cluster | Not an owner; derives descriptors | Not applicable as owner; unplaced derivation | Owner is ePhysicalAI-PCB-Hardware-Designs with eos; ebuild generates `board.yaml` and `boot.yaml` (`ebuild/eos_ai/eos_config_generator.py`) without a design placement (gap G-2 below) |
| Model management | Catalog cluster | Overlapping function | Partial (to move) | `ebuild model` registry and `ebuild quantize` (exits 2, writes nothing) in `ebuild/cli/commands.py`; EI21 moves them toward eAI |
| Specifications/composer | Catalog cluster | Consumer of locks | Not implemented | No `stack.lock` reader (`rg stack.lock ebuild` returns nothing); EB:B03 |
| Runtime clusters (BSP/HAL to Fleet/cloud, Domain packages, Support/retirement) | Catalog clusters | None | Not applicable | ebuild never runs on a device (ADR-201) |
| Family F developer infrastructure | Service family mapping | Home with EoSim and `.github` | Partial | Rows F01 to F11 below |
| B09 Firmware repository | Register (owner "ebuild/stack release; signed artifact store") | Co-owner | Not implemented | No artifact repository; `release.yml` publishes to a GitHub release and PyPI only; EB:B13 |
| C09 Vulnerability management | Register (".github/ebuild; security maintainers") | Co-owner | Partial | `codeql.yml`, `scorecard.yml`, `SECURITY.md`; dependency inventory is the hand-kept `sbom.json` plus release SBOM steps that have not run on a v3.0.x tag; no trace from a vulnerability to a release; EB:B13 (`reusable-kev-scan`, one KEV owner) |
| F01 CI orchestration | Register (".github + ebuild") | Co-owner | Partial | One `CI Gate` (`ci.yml`); zero-test runs fail (`tests/unit/test_empty_test_run_is_not_a_pass.py`); no wrong-architecture check; EI06, EB:B13 |
| F02 CD orchestration | Register ("ebuild + stack release + eFleet") | Co-owner | Not implemented | No promotion through evaluation and authorized release; EB:B13, EI06 |
| F03 Package registry | Register ("ebuild/eApps; artifact registry") | Co-owner | Partial | Recipe registry with SHA-256 pins (`ebuild/packages/registry.py`, `ebuild/packages/recipe.py`); packages are not signed; EB:B06 |
| F04 Artifact storage | Register ("ebuild/stack; external artifact store") | Co-owner | Not implemented | CI artifacts only (`ci.yml` upload, 90 days); EI18 names the evidence store |
| F05 SBOM manager | Register ("ebuild + .github") | Co-owner | Partial | `release.yml` job `release` defines CycloneDX and SPDX steps, not produced for v3.0.x; no target-specific firmware or AI inventory; EB:B13 |
| F09 Dependency manager | Register ("ebuild + stack lockfile") | Co-owner | Partial | `ebuild.lock` for C packages (`ebuild/packages/lockfile.py`); component checkouts track branch `master` (`ebuild/deps/__init__.py`); EB:B01, EB:B03 |
| F11 Reproducible builds | Register ("ebuild + stack") | Co-owner | Not implemented | No two-build comparison; EB:B07 |
| J03 Model conversion | Register ("eAI engineering tools; ebuild") | Co-owner | Not implemented | `ebuild quantize` has no backend and exits 2 ([`docs/quantize-fail-closed.md`](../quantize-fail-closed.md)); EB:B17, EI21 |
| K05 License management | Register ("eApps + ebuild rights inventory") | Co-owner | Partial | `license:` field in every shipped recipe (`ebuild/recipes/*.yaml`); no rights inventory of built artifacts; no backlog item allocates K05 (gap G-6) |
| L04 Driver registry | Register ("eos/drivers; ebuild capability inventory") | Co-owner | Not implemented | `doctor` and `sdk --list` list tools and targets, not driver evidence; EB:B06 defines EC02 records but no backlog item allocates L04 (gap G-6) |
| L10 Manufacturing provisioning | Register ("ePhysicalAI-PCB-Hardware-Designs manufacturing; eSec enrollment; ebuild") | Co-owner | Not implemented | `ebuild flash` is a bench wrapper without identity or calibration records (`ebuild/firmware/flash.py`); EI10, EI21 |
| L11 Hardware test automation | Register ("EoSim + ebuild + hardware lab") | Co-owner | Not implemented | No HIL job; EB:B11, EI22 |
| S2-02 OTA management | Register (shared; "ebuild/stack release" part) | Co-owner of the release part | Not implemented | Same as B09 and F02 |
| S2-21 eCI | Register (".github + ebuild") | Co-owner | Partial | Same as F01 |
| S2-22 eCD | Register ("ebuild + stack release + eFleet") | Co-owner | Not implemented | Same as F02 |
| S2-26 ePackage | Register ("ebuild/eApps; artifact registry; ebuild + stack lockfile") | Co-owner | Partial | Same as F03 and F09 |
| S2-27 eRegistry | Register (binary, firmware and container artifact registry) | Co-owner | Not implemented | Same as F04 and B09 |
| S2-28 eSDK | Register ("ebuild + stack lockfile; eBooks/developer portal") | Co-owner | Partial | `ebuild sdk` generates an SDK (`ebuild/sdk_generator.py`); not pinned to a stack lock; no clean-environment reference build |
| S2-30 eCompliance | Register (SBOM, vulnerability scanning, compliance evidence) | Co-owner | Partial | SBOM steps in `release.yml`; compliance documents are unsupported claims (EBUILD-001, EI16) |
| S2-37 eVuln | Register (".github/ebuild; security maintainers") | Co-owner | Partial | Same as C09 |
| HW32 Separation of dev and production authority | Register (".github/ebuild/eSec") | Co-owner | Partial | Authorize-before-generate API (`ebuild/eos_ai/hardware_gate.py`); `CODEOWNERS` review; no independent signer role; EB:B13, ADR-205 |
| V1006 Native and portable build parity | Register ("ebuild") | Owner | Not implemented | No west or BitBake parity comparison; EB:B05, EI22, EB:B15 |
| V1023 Secure supply-chain evidence | Register ("ebuild/.github") | Owner | Partial | `core/UPSTREAM.yaml` pins, recipe checksums, release SBOM and signing steps; no completed signed release; EB:B13, EI06 |
| V1034 Engineering agents and release authority | Register ("EoStudio/.github/ebuild") | Co-owner | Partial | Agent process documents (`AGENTS.md`, `.ai/`) and `CODEOWNERS` review; no agent work-log or no-self-approval check; EB:B13 |
| V1039 ABI/API versioning and generated bindings | Register ("eos-specs/ebuild") | Co-owner | Not implemented | `sdk/include/eos_sdk.h` is hand-written; no golden vectors; no backlog item allocates V1039 (gaps G-1, G-6) |
| CP03 Common configuration format | Register ("eos-specs + relevant implementation owner") | Implementation owner for project files | Partial | `build.yaml` and `eos.yaml` parsed (`ebuild/core/config.py`); EC01 envelope is a draft; EB:B03 |
| CP04 Unified error codes | Register ("eos-specs + relevant implementation owner") | Consumer | Not implemented | Exit codes 0, 1, 2 only (ERROR-HANDLING.md); EC17, OD-4 |
| ADR-206 verification "One schema copy" | ADR verification row (ebuild `ci.yml`, EI21) | Owner of the check | Partial | `vendor-drift.yml` compares `core/` (which holds `core/eos/schemas/board.schema.yaml`) with the pinned eos revision using `filecmp` (`scripts/check_vendor_drift.py`); no `ci.yml` check and the copy is vendored, not generated |
| flow F24 Z5 CI to Z5 independent signer | Flow matrix (candidate and evidence) | Producer of the candidate | Partial | `release.yml` builds, checksums and signs in one job; no reviewed release intake with role separation; EB:B13, ADR-205 |
| flow F25 Z5 independent signer to Z6 artifact service | Flow matrix (release) | Carrier for its own releases | Partial | `release.yml` jobs `pypi` and `release` publish with `SHA256SUMS.txt` and signature bundles; no consumer-verification test; EB:B13 |
| flow F31 Z5 coding agent or CI identity to production signing key | Flow matrix (forbidden) | Must deny | Partial | No stored signing key is referenced (keyless OIDC in `release.yml`); no negative test for self-sign or self-approve; EB:B13, HW32 |
| flow F01 to F23, F26, F27 | Flow matrix (runtime) | None | Not applicable | Flows between runtime zones Z0 to Z4 and Z6; ebuild runs only in Z5 |
| flow F28 to F30, F32 to F34 | Flow matrix (forbidden, runtime) | None | Not applicable | Denied by runtime owners (eos, eSec, eFirmware); ebuild neither runs in nor bridges those zones |
| Bench programming and serial monitor from a Z5 host | Unplaced flow | Producer (`ebuild flash`, `ebuild monitor`) | Not placed | No flow-matrix row covers engineering-bench programming of a device; EI10 covers controls, not the row (gap G-4) |
| Opt-in LLM request from `ebuild analyze` | Unplaced flow | Producer (`ebuild/eos_ai/llm_integration.py`) | Not placed | No flow-matrix row for Z5 engineering requests to an external model provider (gap G-5) |
| `diagrams/00-end-to-end-flow.mmd` | Diagram | Nodes S1, S2, HGG, DENY, S4, S5, S7, CAND; one path inside S8 | Partial | Stage rows below |
| `diagrams/01-ecosystem.mmd` | Diagram | Nodes ST (CLI entry) and EB "ebuild planes EP0-EP6" | Partial | CLI exists; planes are not separate modules (COMPONENT-DESIGN.md) |
| `diagrams/02-ownership-and-dependencies.mmd` | Diagram | Node BUILD; inbound SPEC, HW, RT, AI, IDE, LOCK; ADR edge "ratified per repo" | Partial | HW (EC03) and RT (vendored) consumed; LOCK not consumed; no ratification record |
| `diagrams/03-adoption-journeys.mmd` | Diagram | Nodes PROBE, NATIVE, GEN | Partial | NATIVE exists (`build`, `test`); PROBE has no `detect` (EB:B04); GEN not wired (EB:B02a) |
| `diagrams/04-hardware-authorization.mmd` | Diagram | Nodes GATE, RIGHT, DENY, STAGE, OUT | Partial | GATE and DENY exist as a library (`ebuild/eos_ai/hardware_gate.py`); RIGHT (EB:B02b), STAGE and OUT not implemented |
| `diagrams/05-build-dag.mmd` | Diagram | Nodes RES, ENV, HSI, FW, OS, ML, HGG, VERIFY, REL | Partial | Placement in [EXECUTION-FLOW.md](EXECUTION-FLOW.md#place-in-the-build-dag-diagram-05) |
| `diagrams/06-runtime.mmd` | Diagram | None | Not applicable | Runtime zones only |
| `diagrams/07-update-feedback.mmd` | Diagram | Nodes PLAN, TEST | Partial | Placement in EXECUTION-FLOW.md |
| `diagrams/08-qualification-lanes.mmd` | Diagram | Nodes B0, B2A, B1, REL, P11, B2B, B3, B4; E0 | Not implemented | Every lane item is proposed; placement in EXECUTION-FLOW.md |
| `diagrams/09-storage-and-silicon.mmd` | Diagram | Beside node HSI (generated headers) | Not placed | ebuild-generated headers are not the reviewed EC04 interface (gap G-2) |
| `baseline/diagrams/07-engineering.mmd` | Diagram | Nodes S, V | Partial | Source and CI tests (`ci.yml`); K (independent signer) is not ebuild |
| `baseline/diagrams/08-gates.mmd` | Diagram | Gates G0, G1, G4, G7 of the register entries above | Not implemented | No register entry above has evidence recorded |
| `baseline/diagrams/01` to `06` | Diagrams | None | Not applicable | Runtime, hardware, storage, daemon, update and control-authority views |
| Stage 1 Intent and discovery | End-to-end stage | Owner (CLI) | Partial | `new`, `init`, `analyze`, `doctor --json`; Journey A commands absent (EB:B04) |
| Stage 2 Engineering plan | End-to-end stage | Owner | Partial | `build.yaml`, `ebuild.lock`, in-process graph; no immutable plan (EB:B07, EC05) |
| Stage 3 Hardware design and validation | End-to-end stage | Gate consumer | Partial | Gate library and `receipts validate`; no protected writer gated (EB:B02a) |
| Stage 4 Native build | End-to-end stage | Owner (adapters and runner) | Partial | Dispatcher and Ninja backend; no `BackendAdapter`; west untested end to end (EB:B05, EI22) |
| Stage 5 Verification | End-to-end stage | Test orchestration | Partial | `test`, `sim` (stand-in), `qemu`; no typed receipts (EI04, EI22) |
| Stage 6 Composition | End-to-end stage | Consumer | Not implemented | No `stack.lock` consumption (EB:B03) |
| Stage 7 Release | End-to-end stage | Candidate preparation | Partial | `release.yml` exists; no green tag release (EI06) |
| Stage 8 Factory and provisioning | End-to-end stage | One of three programming paths | Partial (owner undecided) | `ebuild flash`; EI21, EI10 |
| Stages 9 to 11 | End-to-end stages | None | Not applicable | Runtime stages |
| Stage 12 Feedback and change | End-to-end stage | Issue and ADR participant | Partial | Issues and linked-issue policy (`linked-issue.yml`); no ADR ratification record (EI17) |
| EC01 Product intent envelope | Contract | Consumer and authority | Partial | `build.yaml` (`ebuild/core/config.py`), `eos.yaml` (`ebuild/cli/golden_path.py`); no `project.yaml` (EB:B03) |
| EC02 Target capability record | Contract | Consumer and registry co-owner | Not implemented | No registry records or schema in this repository (EB:B06) |
| EC03 Hardware validation and authorization | Contract | Consumer | Partial | Gate and verifier exist and are tested; no protected entry point calls them (EB:B02a); two verifier implementations ([ebuild#590](https://github.com/embeddedos-org/ebuild/issues/590)) |
| EC04 Hardware/software interface | Contract | Not listed; ebuild derives HSI-like outputs | Not placed | `ebuild/eos_ai/eos_boot_integrator.py`, `tools/cad_pipeline.py` (gap G-2) |
| EC05 Build plan, task and result | Contract | Producer and authority | Not implemented | `ebuild/core/scheduler.py` is in-process only (EB:B07) |
| EC06 Test receipt | Contract | Not listed as consumer (ADR-201 says EP5 collects receipts) | Not implemented | Tracked under EI02 |
| EC07 Component release | Contract | Consumer, and producer of its own release | Not implemented | No component manifest produced or consumed (EB:B03, EB:B13) |
| EC08 Stack lock | Contract | Consumer | Not implemented | No reader (EB:B03) |
| EC09 Programming and installation | Contract | Not listed; `ebuild flash` programs devices | Partial (owner undecided) | EI10, EI21 |
| EC11 Model bundle | Contract | Not listed; `ebuild model` keeps a local registry | Not applicable after EI21 | `.ebuild/models.json` (`ebuild/cli/commands.py`); EI21 |
| EC13 Web, local and worker bridge | Contract | Consumer | Partial | EoStudio calls the CLI; no scoped job contract or fixture (EI07) |
| EC16 Firmware image format | Contract | Not listed; `ebuild package` produces `.efw` | Not placed | `ebuild/build/firmware_image.py` (gap G-3) |
| EC17 Status and error | Contract | Consumer | Not implemented | Exit codes only (EI02, OD-4) |
| EC10, EC12, EC14, EC15, EC18, EC19 | Contracts | None | Not applicable | Runtime, support-ledger and media contracts; EC15 and EC16 code reaches ebuild only through the vendored `core/eboot` |

## Organisation ADRs

The adoption map lists ADR-201, ADR-202, ADR-203, ADR-204, ADR-205 and ADR-208 for ratification (R) and ADR-209 for reference (ref). No `decisions/` directory exists in this repository at d30ae52, so no ratification record exists yet. The adoption issue [ebuild#573](https://github.com/embeddedos-org/ebuild/issues/573) lists one `decisions/RATIFY-ADR-2nn.md` file per ADR. ADR-206 (hardware homes) does not list ebuild for ratification but places one verification in ebuild's `ci.yml`: one authoritative `board.schema.yaml`, other copies generated and checked for equality (EI21). ADR-207 (zones) does not list ebuild. This set cites both where ebuild code touches board facts and zones.

| ADR | Relation | Ratification status at d30ae52 |
| --- | --- | --- |
| [ADR-201](https://github.com/embeddedos-org/.github/blob/master/decisions/ADR-201-engineering-planes-separate-from-runtime-layers.md) Engineering planes EP0-EP6 separate from runtime layers | Ratify | Not started |
| [ADR-202](https://github.com/embeddedos-org/.github/blob/master/decisions/ADR-202-product-envelope-references-native-project-files.md) Product envelope references native project files | Ratify | Not started |
| [ADR-203](https://github.com/embeddedos-org/.github/blob/master/decisions/ADR-203-one-composer-one-contract-index-domain-owned-schemas.md) One composer, one contract index, domain-owned schemas | Ratify | Not started |
| [ADR-204](https://github.com/embeddedos-org/.github/blob/master/decisions/ADR-204-two-entry-journeys-and-three-release-scopes.md) Two entry journeys and three release scopes | Ratify | Not started |
| [ADR-205](https://github.com/embeddedos-org/.github/blob/master/decisions/ADR-205-separate-draft-evidence-generation-signing-and-field-authority.md) Separate drafting, evidence, protected generation, signing, manufacturing and field execution | Ratify | Not started |
| [ADR-208](https://github.com/embeddedos-org/.github/blob/master/decisions/ADR-208-typed-evidence-per-target-operation-and-artifact.md) Typed evidence per exact target, operation and artifact | Ratify | Not started |
| [ADR-209](https://github.com/embeddedos-org/.github/blob/master/decisions/ADR-209-envirosense-first-reference-product.md) EnviroSense is the first reference product | Reference | Not started |

## Contracts produced and consumed

From the [contract index](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/contracts/contract-index.csv):

| Contract | ebuild role | Current schema reference (from the index) | Where it shows in this repository |
| --- | --- | --- | --- |
| EC01 Product intent envelope | Consumer and authority | Draft; no `project.yaml` schema exists | `ebuild/core/config.py` parses `build.yaml`; `eos.yaml` read in `ebuild/cli/commands.py` and `ebuild/cli/golden_path.py` |
| EC02 Target capability record | Consumer (registry owner with target owners) | Draft seed catalogs, no record schema | No registry files in this repository (see [DATA-FLOW.md](DATA-FLOW.md)) |
| EC03 Hardware validation and authorization | Consumer (`HardwareGenerationGate`) | Existing | `ebuild/eos_ai/hardware_gate.py`, `ebuild/eos_ai/hardware_verifier.py`, `ebuild/eos_ai/hardware_contract.py`, `ebuild/validation/receipts.py` |
| EC05 Build plan / task / result | Producer and authority | None | No plan or task record format; `ebuild/core/graph.py` and `ebuild/core/scheduler.py` are in-process only |
| EC07 Component release | Consumer (and producer of its own release) | Existing (`embeddedos-stack` component-v1) | Not consumed; `.github/workflows/release.yml` builds wheels, SBOMs and signatures |
| EC08 Stack lock / coherent release | Consumer | Existing (`embeddedos-stack` manifests) | Not consumed |
| EC13 Web/local/worker bridge | Consumer | None; EoStudio `ebuild_backend.py` calls the CLI | CLI only |
| EC17 Status/error | Consumer | None | Process exit codes only (see [ERROR-HANDLING.md](ERROR-HANDLING.md)) |

Interfaces the code produces or consumes that the index does not list for ebuild: `.efw` images produced through `efwtool` (EC16, gap G-3); derived board and boot descriptors and flash-layout headers (EC04, gap G-2); the eos simulation target spec `sim/<target>/sim.yaml` (schema 1) that `ebuild sim` reads from an eos checkout (gap G-7); device programming (EC09, EI10 and EI21); the local model registry (EC11, EI21). Backlog items that ebuild owns also cite EC04, EC06, EC09, EC10, EC11, EC15 and EC16; those are listed where they apply in the other files.

## Backlog items owned

Every item is a proposal (`status: proposed` in the [backlog](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/backlog/ecosystem-backlog.yaml)); none has evidence recorded yet.

| Item | Title | Role | GitHub issue |
| --- | --- | --- | --- |
| EB:B01 | Baseline and version reconciliation | Primary | [ebuild#556](https://github.com/embeddedos-org/ebuild/issues/556) |
| EB:B02a | HardwareGenerationGate core coverage | Primary | [ebuild#156](https://github.com/embeddedos-org/ebuild/issues/156) |
| EB:B02b | Hardware-scope admission and rights | Primary | [ebuild#557](https://github.com/embeddedos-org/ebuild/issues/557) |
| EB:B03 | Versioned manifest and artifact contracts | Primary | [ebuild#558](https://github.com/embeddedos-org/ebuild/issues/558) |
| EB:B04 | Read-only import and doctor | Primary | [ebuild#559](https://github.com/embeddedos-org/ebuild/issues/559) |
| EB:B05 | Native adapter SDK and real MCU fixture | Primary | [ebuild#560](https://github.com/embeddedos-org/ebuild/issues/560) |
| EB:B06 | OS and tool discovery registry | Primary | [ebuild#561](https://github.com/embeddedos-org/ebuild/issues/561) |
| EB:B07 | Dependency DAG, cache and reproducibility | Primary | [ebuild#562](https://github.com/embeddedos-org/ebuild/issues/562) |
| EB:B08 | AutoSchematic and project documents | Co-owner | [ePhysicalAI-PCB-Hardware-Designs#148](https://github.com/embeddedos-org/ePhysicalAI-PCB-Hardware-Designs/issues/148) |
| EB:B09 | Parametric enclosure and 3D print export | Co-owner | [ePhysicalAI-PCB-Hardware-Designs#149](https://github.com/embeddedos-org/ePhysicalAI-PCB-Hardware-Designs/issues/149) |
| EB:B11 | EoSim simulation and HIL evidence | Co-owner | [EoSim#190](https://github.com/embeddedos-org/EoSim/issues/190) |
| EB:B12 | Native EoS and vendor-board reference | Co-owner | [eos#616](https://github.com/embeddedos-org/eos/issues/616) |
| EB:B13 | Secure release and PR evidence | Primary | [ebuild#563](https://github.com/embeddedos-org/ebuild/issues/563) |
| EB:B14 | External developer pilot | Primary | [ebuild#564](https://github.com/embeddedos-org/ebuild/issues/564) |
| EB:B15 | Linux and vendor SDK expansion | Primary | [ebuild#565](https://github.com/embeddedos-org/ebuild/issues/565) |
| EB:B16 | Enterprise runner and robotics | Primary | [ebuild#566](https://github.com/embeddedos-org/ebuild/issues/566) |
| EB:B17 | Silicon and model compilation adapters | Primary | [ebuild#567](https://github.com/embeddedos-org/ebuild/issues/567) |
| EI03 | Hardware rights and generation-scope admission | Co-owner | [ePhysicalAI-PCB-Hardware-Designs#150](https://github.com/embeddedos-org/ePhysicalAI-PCB-Hardware-Designs/issues/150) |
| EI04 | Test evidence semantics before promotion | Co-owner | [EoSim#191](https://github.com/embeddedos-org/EoSim/issues/191) |
| EI06 | Independent build-tool release lane | Primary | [ebuild#569](https://github.com/embeddedos-org/ebuild/issues/569) |
| EI07 | PhysicalAI-CAD draft/validation/generation boundary | Co-owner | [EoStudio#149](https://github.com/embeddedos-org/EoStudio/issues/149) |
| EI08 | Reference EnviroSense profile and coherent deployment | Co-owner | [embeddedos-stack#68](https://github.com/embeddedos-org/embeddedos-stack/issues/68) |
| EI11a | Standalone developer pilot | Primary | [ebuild#570](https://github.com/embeddedos-org/ebuild/issues/570) |
| EI16 | Claims and evidence cleanup | Co-owner | [.github#57](https://github.com/embeddedos-org/.github/issues/57) |
| EI17 | Architecture doc set wave 1 | Primary | [ebuild#571](https://github.com/embeddedos-org/ebuild/issues/571) |
| EI21 | Component boundary migrations | Co-owner | [eOffice#140](https://github.com/embeddedos-org/eOffice/issues/140) |
| EI22 | Virtual MCU chain | Primary | [ebuild#572](https://github.com/embeddedos-org/ebuild/issues/572) |
| EI28 | Typed results and not-run reporting in component repositories | Co-owner | [.github#61](https://github.com/embeddedos-org/.github/issues/61) |

Key adoption actions from the adoption map: reconcile the Python floor and version metadata (EB:B01); pinned-by-default builds and `layers/*` pins (EB:B01); gate inventory across every protected entry point under ebuild#156 (EB:B02a); one lock file (EB:B03); one green release whose tag equals the package version (EBUILD-002), with workflows moved onto the allowlist (EI06); remove unsupported compliance claims (EBUILD-001) (EI16); correct [`docs/architecture.md`](../architecture.md), which says 18 commands while the CLI has 35 (EI17).

## Repository-local ADRs and design documents

ebuild has neither `decisions/` nor `docs/adr/` at d30ae52 and no ADR of its own. The vendored-source policy that `core/UPSTREAM.yaml` enforces comes from eos ADR-019 (Proposed) and eos ADR-017, which live in the eos repository. Every design document and decision record found in the tree is reconciled below.

| Document | Kind | Relation to this set | Note |
| --- | --- | --- | --- |
| [`docs/architecture.md`](../architecture.md) | Legacy architecture overview | Superseded, with conflicts | Says 18 commands (35 exist); says the CLI loads plugins at startup (no caller); calls `ebuild package` a deliverable ZIP (that is `package-deliverable`; `package` makes `.efw`); says layers are "activated via `--with`" (no such option; `CMakeLists.txt` uses `EOS_WITH_*`); describes the `safety-critical` template as standards-compliant (EI16). EI17 corrects it |
| [`docs/quantize-mcu-target.md`](../quantize-mcu-target.md) | Unnumbered "architecture decision (2026-10-08)" | Conflict in ownership | Decides quantization formats for `ebuild quantize`; EI21 moves `model` and `quantize` toward eAI, and ADR-207 decision 3 puts model admission in eAI. Tracked by EI21 |
| [`docs/quantize-fail-closed.md`](../quantize-fail-closed.md) | Design invariant | Agrees | Matches ADR-208 decision 3 (a stub is never a pass) and the code (`quantize` exits 2); ownership follows EI21 |
| [`docs/quantize.md`](../quantize.md) | CLI contract | Agrees | Same as above |
| [`docs/golden-path.md`](../golden-path.md) | Flow description | Agrees | States that `ebuild sim` is a QEMU stand-in, not EoSim (EI22) |
| [`docs/dependency-management.md`](../dependency-management.md) | Resolution design | Agrees on resolution order; conflict on pinning | Resolution order matches `DepsManager.get_repo_path`; "Pin to a version tag" (`--eboot-branch v0.2.0`) conflicts with architecture.md §3.3 (full commit identity; a tag is a discovery alias). EB:B01, EB:B03 |
| [`docs/compatibility.md`](../compatibility.md) | Support matrix | Conflict | Python 3.9 minimum versus `requires-python = ">=3.8"`; host and tool support marks not backed by CI legs. EB:B01, EI16 |
| [`docs/cli-test.md`](../cli-test.md) | Command contract | Agrees | Matches `_ran_no_tests` and exit-code propagation in `ebuild/cli/commands.py` |
| [`docs/ai-input-formats.md`](../ai-input-formats.md), [`docs/eos_ai_guide.md`](../eos_ai_guide.md) | Analyzer guides | Agree on inputs | Do not describe the generators as gated; protected-generation wording follows EB:B02a |
| [`docs/guides/customization.md`](../guides/customization.md) | Plugin guide | Conflict | Describes lifecycle hooks as active; the CLI never calls them (EB:B05) |
| [`docs/guides/overlays.md`](../guides/overlays.md) | Overlay design | Conflict | No overlay command is registered (`docs/wiki/Feature-Status.md` agrees); overlays arrive with `import --apply` (EB:B04) |
| [`docs/guides/adding_a_board.md`](../guides/adding_a_board.md) | Board guide | Agrees in scope | Board facts belong to ePhysicalAI-PCB-Hardware-Designs (ADR-206); see gap G-2 |
| [`docs/wiki/Feature-Status.md`](../wiki/Feature-Status.md), [`docs/wiki/EoS-Integration.md`](../wiki/EoS-Integration.md), [`docs/wiki/Security.md`](../wiki/Security.md) | Status and integration pages | Agree | Same limits as this set (stand-in simulation, gate not wired, no certification held) |
| [`docs/book/book.md`](../book/book.md) | Book | Superseded for architecture content | Not reconciled line by line; architecture statements there are not verified by this set |
| `docs/compliance/*.md`, `docs/certification/CERTIFICATION_ROADMAP.md`, `docs/qms/quality_management_system.md`, `sdk/docs/compliance/*.md`, `sdk/docs/qms/quality_management_system.md` | Compliance documents | Conflict with the evidence rule | Unsupported claims (EBUILD-001); EI16 |
| `hardware/README.md`, `sdk/README.md` | Intake and SDK readmes | Not placed | Gaps G-2 and G-1 |
| `core/eos/docs/architecture.md`, `core/eboot/docs/architecture.md` | Vendored upstream documents | Superseded by upstream | Authority is the eos and eBoot repositories and their own sets (EI17) |
| `layers/eosuite/docs/ADR-001-deployment-architecture.md` | Vendored decision record, status "Accepted" | Conflict with the ADR register | Its number lies in the organisation range ADR-001 to ADR-011 reserved for eos; register rule 6 requires a repository prefix for colliding local series; the eApps repository no longer carries it (gap G-8) |
| `ORCHESTRATION.md`, `MODES.md`, `AGENTS.md`, `CLAUDE.md`, `.ai/*.md`, `VERIFY.md` | Process documents | Agree | PASS, FAIL, NOT RUN and UNKNOWN states match ADR-208 language; no product design content |
| `llms-full.txt` | Generated summary | Conflict | Lines 138 and 146 repeat the 18-command and plugin statements (EI17) |
| `run_all_tests.py` | Test runner | Conflict with the claims rule | Prints "production-ready tests" (EI16) |

## How to keep the set current

1. When a change touches a cited path, update the file that cites it and move the "Last verified against" line to the new commit.
2. When a backlog item lands, move its text from "Target state" to "Current state" with the evidence path (workflow job or receipt), update its row in [Design-flow traceability](#design-flow-traceability) and remove its row from the Gaps table.
3. When a `decisions/RATIFY-ADR-2nn.md` record is merged, update the ratification table above.
4. When a top-level directory is added or removed, update the [subsystem coverage](#subsystem-coverage) table and COMPONENT-DESIGN.md in the same pull request.
5. Run `npx -y markdownlint-cli2 "docs/architecture/*.md"` and check that every Mermaid block renders on GitHub.
6. Keep security findings out of this set; they follow the EI15 private-advisory track.

## Organisation design

- Package: <https://github.com/embeddedos-org/.github/tree/master/docs/ecosystem>
- End-to-end flow: <https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/end-to-end-flow.md>
- Adoption issue: [embeddedos-org/ebuild#573](https://github.com/embeddedos-org/ebuild/issues/573)
- Backlog issues: [EB:B01 #556](https://github.com/embeddedos-org/ebuild/issues/556), [EB:B02a #156](https://github.com/embeddedos-org/ebuild/issues/156), [EB:B02b #557](https://github.com/embeddedos-org/ebuild/issues/557), [EB:B03 #558](https://github.com/embeddedos-org/ebuild/issues/558), [EB:B04 #559](https://github.com/embeddedos-org/ebuild/issues/559), [EB:B05 #560](https://github.com/embeddedos-org/ebuild/issues/560), [EB:B06 #561](https://github.com/embeddedos-org/ebuild/issues/561), [EB:B07 #562](https://github.com/embeddedos-org/ebuild/issues/562), [EB:B13 #563](https://github.com/embeddedos-org/ebuild/issues/563), [EB:B14 #564](https://github.com/embeddedos-org/ebuild/issues/564), [EB:B15 #565](https://github.com/embeddedos-org/ebuild/issues/565), [EB:B16 #566](https://github.com/embeddedos-org/ebuild/issues/566), [EB:B17 #567](https://github.com/embeddedos-org/ebuild/issues/567), [EI06 #569](https://github.com/embeddedos-org/ebuild/issues/569), [EI11a #570](https://github.com/embeddedos-org/ebuild/issues/570), [EI17 #571](https://github.com/embeddedos-org/ebuild/issues/571), [EI22 #572](https://github.com/embeddedos-org/ebuild/issues/572); co-owned items are linked in the table above.

## Gap tracking

The gaps from the first edition that no existing backlog item covered are tracked in [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) (one checklist; P1 gaps have their own linked issues, [ebuild#590](https://github.com/embeddedos-org/ebuild/issues/590) and [ebuild#591](https://github.com/embeddedos-org/ebuild/issues/591)). Organisation-level gaps found in the same pass became backlog items EI27 to EI35 in the [ecosystem backlog](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/backlog/ecosystem-backlog.yaml). Gaps found in the second pass (2026-12-16, design-flow traceability) are in the "Second pass" section of [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598); those whose fix belongs in the organisation design are tracked there by EI36 to EI40 in the [ecosystem backlog](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/backlog/ecosystem-backlog.yaml) or by open decisions OD-13 to OD-16 ([open decisions](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/open-decisions.md)).

## Gaps

| ID | Gap | Evidence | Tracked by |
| --- | --- | --- | --- |
| | No ADR ratification records; no `decisions/` directory | `ls decisions docs/adr` fails at d30ae52; EI17 requires an ADR directory with ratification records | EI17 ([ebuild#571](https://github.com/embeddedos-org/ebuild/issues/571)), [ebuild#573](https://github.com/embeddedos-org/ebuild/issues/573) |
| | `docs/architecture.md` and `llms-full.txt` say 18 commands and that plugins load at startup; `docs/architecture.md` also misnames `package` and the layer switch | [`docs/architecture.md`](../architecture.md) "CLI" and "Layer System"; `llms-full.txt` lines 138 and 146; 35 commands enumerated from `cli.commands` at d30ae52 | EI17 |
| | Audited maturity Beta, but ADR-208's proposed Beta floor needs a signed release, which does not exist | ADR-208 decision 4; `gh run list --workflow release.yml`: the runs for tags v3.0.0 and v3.0.1 concluded failure and no GitHub release exists for them; see [EXECUTION-FLOW.md](EXECUTION-FLOW.md) | EI06 ([ebuild#569](https://github.com/embeddedos-org/ebuild/issues/569)) |
| G-1 | `sdk/` (hand-written `eos_sdk.h`, version 0.1.0) has no home in the design; the generated bindings that register V1039 assigns to eos-specs and ebuild have no implementation | `sdk/include/eos_sdk.h`; capability register V1039; architecture.md ownership table has no SDK-header row | tracked in [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) |
| G-2 | ebuild derives eos and eBoot board descriptors, boot layouts, flash-layout headers, linker scripts and DTS from hardware inputs and keeps sample board descriptors, but ADR-206 decision 1 and EI34 name only eos, EoSim and eBoot as derived-descriptor holders, and EC04 does not list ebuild; the outputs carry no board ID or pinned hardware commit | `ebuild/eos_ai/eos_config_generator.py`, `ebuild/eos_ai/eos_boot_integrator.py`, `tools/cad_pipeline.py`, `hardware/board/*.yaml`; ADR-206; EI34; contract index EC04 | tracked in [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) |
| G-3 | `ebuild package` produces EC16 firmware images through `efwtool`, but the contract index lists only eBoot and eFirmware tools as EC16 producers | `ebuild/build/firmware_image.py`, `ebuild/cli/commands.py` `package`; contract index EC16 row | tracked in [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) |
| G-4 | The flow matrix has no row for engineering-bench device programming and serial monitoring from a Z5 host (`ebuild flash`, `ebuild monitor`, and the other two programming paths named in EI21); EI10 sets controls but no flow row states authority and negative acceptance | `ebuild/firmware/flash.py`, `ebuild/cli/commands.py` `flash` and `monitor`; `flow-matrix.csv` (F20 is Z4 updated to Z0, F27 is factory to Z1 enrolment); EI10 acceptance | tracked in [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) |
| G-5 | The flow matrix has no row for Z5 engineering-tool requests to an external model provider; `ebuild analyze` can send a hardware description to an Ollama or OpenAI-compatible endpoint when the user selects it | `ebuild/eos_ai/llm_integration.py` (`OLLAMA_URL`, `OPENAI_URL`); `flow-matrix.csv` (F33 covers only Z3 model workers); architecture.md §3.1 ("do not require upload of proprietary source") | tracked in [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) |
| G-6 | Register entries co-owned by ebuild have no backlog allocation: V1039, L04, K05 (and J03 beyond EB:B17's single backend result); no backlog item cites them | `capability-register.json` owners; `rg` for these IDs in `ecosystem-backlog.yaml` returns no match | tracked in [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) |
| G-7 | `ebuild sim` consumes the eos simulation target spec `sim/<target>/sim.yaml` (schema 1), an interface the contract index does not list | `ebuild/cli/golden_path.py` `_load_sim_target`; contract index; EI29 list | tracked in [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) |
| G-8 | Vendored `layers/eosuite/docs/ADR-001-deployment-architecture.md` (status "Accepted") uses a number in the reserved organisation range and is not in the ADR register | `layers/eosuite/docs/ADR-001-deployment-architecture.md`; `.github` `decisions/README.md` rule 6 and the range table | tracked in [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) |
| | Built outputs are committed under `examples/*/_build/` | See [COMPONENT-DESIGN.md](COMPONENT-DESIGN.md#gaps) | tracked in [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) |
