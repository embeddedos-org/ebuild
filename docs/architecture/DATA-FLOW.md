# ebuild: Data flow

- Status: Proposed
- Last verified against: master at d30ae52
- Organisation design: EoS v10.2.1 (`.github/docs/ecosystem/`)

## Data objects and formats

| Object | Format | Producer | Consumer | Cross-repository contract | Path or code |
| --- | --- | --- | --- | --- | --- |
| `build.yaml` | YAML: `project` (or top-level `name`, `version`), `backend`, `backend_config`, legacy `cmake`, `system`, `flash`, `targets`, `toolchain`, `packages` | Project author | `load_config` | EC01 (with `eos.yaml`) | `ebuild/core/config.py`; example `examples/hello_world/build.yaml` |
| `eos.yaml` | YAML; `system.board` written by `configure --board` | Project author, `ebuild new`, `ebuild init`, `ebuild configure` | `build`, `sim`, generators | EC01 | `ebuild/cli/commands.py` (`_record_board_selection`), `ebuild/cli/golden_path.py` (`_project_board`); templates `ebuild/templates/*/eos.yaml.template` |
| `ebuild.lock` | YAML: `lockfile_version: 1`, `packages.<name>.{version, url, checksum, build}` | `ebuild install`, `ebuild add` | Package resolver (compares `url`, `checksum`, `build` through `Lockfile.CHECKED_FIELDS`) | Project lock under EB:B03 and ADR-202 | `ebuild/packages/lockfile.py` |
| Package recipe | YAML: `package`, `version`, `description`, `license`, `url`, `checksum` (`sha256:<64 hex>`), `build` (`cmake`, `autoconf`, `make`, `meson`, `custom`), `configure_args`, `build_args`, `install_args`, `patches`, `dependencies` | Shipped, project-local `recipes/`, remote index | Registry and fetcher | None | `ebuild/recipes/*.yaml`, `ebuild/packages/recipe.py` |
| Remote package index | JSON and recipes cached under `~/.ebuild/index/` (override `EBUILD_INDEX_PATH`, `EBUILD_CACHE_DIR`); 10 MB cap; 24 h TTL | Index URL (empty default `DEFAULT_INDEX_URL`) | `update-index`, `search` | None | `ebuild/packages/index_sync.py` |
| Repository cache config | `~/.ebuild/config.yaml` with `repos.<name>.{url, branch, path}` and `cache_dir`; clones under `~/.ebuild/repos/<name>/` | `ebuild setup`, `ebuild repos` | Generators, `sim`, `integration`, `package` | Pins under EB:B01 | `ebuild/deps/manager.py`, `ebuild/deps/__init__.py` (`DEFAULT_CONFIG`) |
| eos simulation target spec | YAML `sim/<target>/sim.yaml` in an eos checkout, `schema: 1`, keys `includes`, `sources`, `cflags`, `ldflags`, `linker_script`, `libs`, `qemu.machine`, `qemu.args` | eos | `ebuild sim` (`_load_sim_target`, `build_sim_image`, `run_qemu`) | Not in the contract index (gap) | `ebuild/cli/golden_path.py` |
| Build outputs | `build.ninja`, `compile_commands.json`, binaries under `_build/` | Ninja backend, native tools | Developer, `test` | EC05 (target) | `ebuild/build/ninja_backend.py`, `ebuild/build/layout.py` |
| Package build tree | `_build/packages/<name>-<version>/{src,build,install,.built,build.log}` | Package builder | Ninja backend (include and lib paths) | None | `ebuild/packages/cache.py` |
| Hardware inputs | Text, YAML board description, KiCad `.kicad_sch` and `.kicad_pcb`, Eagle, BOM CSV | Hardware author | `analyze`, `pipeline --hardware`, `generate-project`, `generate-board`, `tools/cad_pipeline.py` | EC03, EC04 (target) | `ebuild/eos_ai/kicad_parser.py`, `ebuild/eos_ai/eagle_parser.py`, `ebuild/eos_ai/eos_hw_analyzer.py`; samples `hardware/board/`, `samples/eos_reference_board.kicad_pcb` |
| Hardware profile | In-memory `HardwareProfile` (MCU, memory regions, pins, peripherals, `get_eos_enables()`) | Analyzer | Generators, SDK generator | None | `ebuild/eos_ai/eos_hw_analyzer.py` |
| Generated configuration | `board.yaml`, `boot.yaml`, `build.yaml`, `eos_product_config.h`, `eboot_flash_layout.h`, and from `tools/cad_pipeline.py` `eos_generated.ld`, `eos_generated.dts`, `eos_recipe.yaml`, `eos_toolchain.cmake` | `analyze`, `pipeline`, `generate-board`, `generate-boot`, `tools/cad_pipeline.py` | eos and eBoot builds | EC04 (target; ebuild not listed, gap) | `ebuild/eos_ai/eos_config_generator.py`, `ebuild/eos_ai/eos_boot_integrator.py`, `tools/cad_pipeline.py` |
| Hardware validation receipt and bundle | JSON receipt plus bundle directory validated against nine v1 schema files (`common`, `product-contract`, `requirements`, `product-manifest`, `validation-cases`, `validation-receipt`, `evidence-index`, `bundle`, `repository-bundle`); schema URIs under `https://embeddedos.org/schemas/hardware-validation/v1/` | ePhysicalAI-PCB-Hardware-Designs | `receipts validate`, `HardwareGenerationGate` | EC03 | `ebuild/eos_ai/hardware_contract.py` (`SCHEMA_FILES`, `RECEIPT_SCHEMA_URI`), `ebuild/validation/receipts.py` |
| Consumer pin | `ContractPin`: canonical repository, 40-character commit, contract version `1.0.0`, receipt schema URI and digest, schema-set digest, bundle digest, receipt digest; `ReceiptPin` for the CLI: commit, contract version, schema digest, bundle digest | Consumer configuration | Gate and CLI | EC03 | `ebuild/eos_ai/hardware_contract.py`, `ebuild/validation/receipts.py`, `ebuild/cli/commands.py` `receipts validate` options |
| Authorization verdict | `VerificationResult` (`product_id`, `source_commit`, `digests`, `gates`, `denials`); `ReceiptVerdict` (`authorized`, `reasons`, `product_id`) | Gate, CLI | Caller | EC03 | `ebuild/eos_ai/hardware_contract.py`, `ebuild/validation/receipts.py` |
| eFirmware image | `.efw` via eFirmware `efwtool pack` with optional load and entry addresses, then `efwtool verify` | `ebuild package` | Device programming, EoSim | EC16 (eBoot and eFirmware own the format; ebuild not listed as producer, gap) | `ebuild/build/firmware_image.py`, `ebuild/cli/commands.py` `package` |
| Simulation log | Text, `_build/sim/sim.log` | `ebuild sim` | Developer, CI | Not EC06 evidence (EI04) | `ebuild/cli/golden_path.py` |
| QEMU boot log and initramfs | Text `boot-<arch>.log` in the build directory (`ebuild qemu`); initramfs in `newc` cpio format (`ebuild integration` and `ebuild qemu`) | `ebuild qemu`, `ebuild integration` | Developer, CI | Not EC06 evidence | `ebuild/cli/integration.py` (`_create_initramfs`, `_boot_qemu`) |
| Environment report | JSON list of `{name, status, detail, fix}` from `doctor --json`; status `ok`, `missing` or `warn` | `ebuild doctor` | CI, EoStudio | EC02 host part (target) | `ebuild/cli/commands.py` `doctor`, `ebuild/system/doctor.py` |
| Model registry | JSON `.ebuild/models.json` in the working directory; entry keys `name`, `digest`, `target`, `format`, `calibration_hash`, `source_path`, `registered_at`; `model pin` prints `<name>@sha256:<digest>` | `ebuild model register/verify` | `ebuild model list/show/pin` | EC11 (eAI, target under EI21) | `ebuild/cli/commands.py` (`_models_registry_path`, `register`, `pin`) |
| SDK and deliverable | Directory tree (toolchain file, sysroot layout, eBoot board config); ZIP of sources from `SOURCE_REPOS` | `ebuild sdk`, `package-deliverable` | Developer | None | `ebuild/sdk_generator.py`, `ebuild/deliverable_packager.py` |
| Release artifacts | Wheel, sdist, `SHA256SUMS.txt`, `sbom.cdx.json`, `sbom.spdx.json`, `*.sig.bundle`, cross-compiled `.tar.gz` | `release.yml` | GitHub release, PyPI | EC07 (target) | `.github/workflows/release.yml` |
| Static SBOM file | CycloneDX 1.5 JSON committed at the root, component `eos-platform` 0.1.0 | Hand-maintained | Readers; `nightly.yml` job `sbom-validation` checks only that `bomFormat` is `CycloneDX` | Not generated | `sbom.json` |

## Flow diagram

```mermaid
flowchart LR
  BY["build.yaml"] --> CFG["core/config.py"]
  EY["eos.yaml"] --> CLI["ebuild CLI"]
  CFG --> GRAPH["core/graph.py"]
  REC["recipes: project, shipped, ~/.ebuild/index"] --> RES["packages/resolver.py"]
  LOCK["ebuild.lock"] <--> RES
  RES --> FETCH["packages/fetcher.py: download + SHA-256"]
  FETCH --> PB["_build/packages/name-version"]
  GRAPH --> NINJA["build.ninja + compile_commands.json"]
  PB --> NINJA
  NINJA --> BIN["binaries in _build"]
  CLI --> DISP["native backend: CMake, Make, Meson, Cargo, Kbuild"]
  DISP --> BIN
  HWIN["KiCad, Eagle, BOM, text"] --> ANA["eos_ai analyzers"]
  ANA --> GEN["board.yaml, boot.yaml, build.yaml, headers"]
  RCPT["V0-V4 receipt + bundle (EC03)"] --> VER["receipts validate / HardwareGenerationGate"]
  PIN["consumer pin"] --> VER
  VER --> VERD["AUTHORIZED or denial codes"]
  SIMSPEC["eos sim/target/sim.yaml"] --> SIM["ebuild sim: sim.log"]
  BIN --> EFW["ebuild package: .efw via efwtool"]
  BIN --> SIM
  BIN --> TEST["ebuild test: runner counts"]
  EFW --> DEV["ebuild flash: bench device"]
  REL["release.yml: wheel, SBOM, SHA256SUMS, signatures"] --> PUB["GitHub release, PyPI"]
```

## Flow-matrix rows

ebuild runs only in zone Z5 (ADR-207). Of the 34 rows in the baseline [flow matrix](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/baseline/flow-matrix.csv), three involve a Z5 engineering or CI party; ebuild takes part in all three. The other 31 rows connect runtime zones Z0 to Z4 and Z6 and are not applicable (see [README.md](README.md#design-flow-traceability)).

| Flow | Source to destination | Class | Required authority or constraint | Negative acceptance | ebuild mechanism today | Status |
| --- | --- | --- | --- | --- | --- | --- |
| flow F24 | Z5 CI to Z5 independent signer | candidate/evidence, reviewed release intake | Source digest, tests, role separation | Unapproved candidate rejected; no key export | `release.yml` jobs `validate`, `cibuildwheel`, `cross-compile` produce the candidate and job `release` computes `SHA256SUMS.txt`, SBOMs and keyless signature bundles in the same workflow; there is no reviewed intake step and no separate signer role | Partial (EB:B13, EI06, ADR-205) |
| flow F25 | Z5 independent signer to Z6 artifact service | release, authorized publish | Signed manifest and actual artifact digest | Consumer verification failure | `release.yml` job `pypi` (trusted publishing) and job `release` (GitHub release with checksums and signature bundles); no signed manifest (EC07) and no consumer-verification test | Partial (EB:B13) |
| flow F31 | Z5 coding agent or CI identity to Z5 production signing key | forbidden | DENY | Attempt to self-sign or self-approve rejected | No production signing key is referenced by any workflow (signing is keyless OIDC); `CODEOWNERS` review and `ci.yml` job `ci-gate` apply to every pull request; no negative test exercises a self-sign or self-approve attempt | Partial (EB:B13, HW32) |

Data that ebuild moves but that no flow-matrix row covers:

| Movement | Source to destination | Mechanism | Status |
| --- | --- | --- | --- |
| Device programming and serial monitoring on a bench | Z5 developer host to a device | `ebuild flash` (`ebuild/firmware/flash.py`), `ebuild monitor` (`ebuild/cli/commands.py`) | No row (README gap G-4) |
| Opt-in model-provider request | Z5 developer host to an external Ollama or OpenAI-compatible endpoint | `LLMClient.analyze` (`ebuild/eos_ai/llm_integration.py`) | No row (README gap G-5) |
| Hardware receipts | ePhysicalAI-PCB-Hardware-Designs to the ebuild gate, both in Z5 | EC03 | Governed by EC03; no flow row needed |
| Package and index downloads | Upstream archive hosts to the developer host | `PackageFetcher`, `IndexSyncManager` | Engineering supply chain; governed by EB:B13 and the stage 4 consent rule, not the runtime flow matrix |

## Persistence

- **Project directory.** `build.yaml`, `eos.yaml`, `ebuild.lock`, the build directory (default `_build`, `_build/sim` for `sim`, `_integration_build` for `qemu` and `integration`) and `.ebuild/models.json` (`ebuild/cli/commands.py`, `ebuild/cli/integration.py`, `ebuild/cli/golden_path.py`).
- **User home.** `~/.ebuild/config.yaml`, `~/.ebuild/repos/`, `~/.ebuild/index/` (`ebuild/deps/__init__.py`, `ebuild/deps/manager.py`, `ebuild/packages/index_sync.py`).
- **Generated project trees.** `EosProjectGenerator` writes a pruned copy of eos and eBoot to an output directory, or a git branch (`customer/generated` by default) in existing checkouts (`ebuild/eos_ai/eos_project_generator.py`).
- **CI artifacts.** `ci.yml` uploads the wheel as `ebuild-wheel` with 90-day retention; `release.yml` passes wheels and cross artifacts between jobs. There is no evidence store; EI18 names one at organisation level.
- **Nothing is written to a database or a remote service by ebuild itself.** The optional LLM client in `ebuild/eos_ai/llm_integration.py` sends prompts to a configured HTTP endpoint (Ollama on `localhost:11434` by default) when the user selects it.

## Provenance and evidence records produced

- **Package provenance.** `ebuild.lock` records version, URL and SHA-256 checksum per package; the fetcher verifies the checksum on download (`ebuild/packages/fetcher.py`).
- **Vendored-source provenance.** `core/UPSTREAM.yaml` pins `core/eos` and `core/eboot` to full commits with a grandfathered `baseline_drift` (41 and 46); `scripts/check_vendor_drift.py` compares the snapshots in `vendor-drift.yml`. `layers/*` has no pin.
- **Hardware authorization verdict.** `HardwareReceiptVerifier` returns structured `VerificationResult` with `DigestEvidence`, `GateEvidence` and `DenialEvidence` (`ebuild/eos_ai/hardware_contract.py`); `receipts validate` prints `AUTHORIZED <product>` or denial reasons. Neither is written to a file.
- **Model provenance.** `ebuild model register` records a SHA-256 digest and calibration hash per model in `.ebuild/models.json`; this is a local record, not an EC11 bundle (`ebuild/cli/commands.py`).
- **Release provenance.** `release.yml` defines SHA-256 checksums, CycloneDX and SPDX SBOMs and Sigstore keyless signature bundles. No tag run of `release.yml` has produced them for v3.0.x (see [EXECUTION-FLOW.md](EXECUTION-FLOW.md)).
- **Test and simulation results** are console output and log files; ebuild produces no typed receipt (EC06) and no ADR-208 evidence record.

## Current state

ebuild's data model is file based and local: YAML in, native build outputs and logs out. One lock file exists (`ebuild.lock`) and covers C packages only. The only cross-repository contract implemented on the consumer side is EC03. ebuild also reads one eos file format (`sim/<target>/sim.yaml`) and produces two formats owned elsewhere (`.efw` through `efwtool`, eos and eBoot configuration), none of which the contract index records for ebuild. There is no `project.yaml`, no plan or task record (EC05), no consumption of `stack.lock` (EC08) or component manifests (EC07), and no EC02 registry in this repository (`ls registry` fails; the seeds live in the organisation design package). Of the three Z5 flow-matrix rows, none is fully implemented.

## Target state (v10.2.1)

- **EC01 envelope (EB:B03, ADR-202).** `build.yaml` and `eos.yaml` keep their semantics; `build.yaml` gains a `schema:` discriminator and unknown-key warnings; an optional `project.yaml` references native files; there is one project lock (whether `ebuild.lock` itself or a rename) that references the composer `stack.lock` digest, and `release.json` references both. No third configuration file and no second lock.
- **EC05 plan and task records (EB:B07).** Immutable task DAG with declared inputs, outputs, tool and environment locks, timeout, authorization class and native result.
- **EC02 registry (EB:B06).** A record schema (owner, evidence, checked_at, licence, score) into which the two seed files migrate; catalogued never means supported.
- **EC06 receipts (ADR-208, EI04, EI22).** `ebuild sim` results are labelled as QEMU stand-in results, not EoSim evidence; an ebuild-to-EoSim connector passes the built image and fixture metadata to EoSim, which issues the receipts.
- **EC07 and EC08 (EB:B13, EI06).** ebuild produces a component release record with a single version source, and consumes stack locks by commit SHA and digest.
- **Flows F24, F25, F31 (EB:B13, ADR-205).** Candidates reach a separate signer through a reviewed intake; publication carries a signed manifest that consumers verify; a negative test shows that a CI or agent identity cannot sign or approve its own candidate.
- **Evidence (ADR-205, ADR-208).** Gate decisions, build results and release candidates carry digests and are bound to the exact bytes they cover.

## Gaps

| Gap | Evidence | Tracked by |
| --- | --- | --- |
| `build.yaml` has no `schema:` discriminator and no unknown-key warning at the top level (only `toolchain` keys are checked) | `ebuild/core/config.py` (`_TOOLCHAIN_FIELDS` check only) | EB:B03 ([ebuild#558](https://github.com/embeddedos-org/ebuild/issues/558)) |
| No `project.yaml` envelope and no lock relation to `stack.lock` or `release.json` | `rg` for `project.yaml`, `stack.lock` and `release.json` under `ebuild/` returns nothing | EB:B03 |
| No EC05 plan, task or result record | `ebuild/core/scheduler.py` runs callables in-process; no serialised plan | EB:B07 ([ebuild#562](https://github.com/embeddedos-org/ebuild/issues/562)) |
| EC02 registry records are not in this repository and have no schema | `ls registry` fails at d30ae52; contract index EC02 row | EB:B06 ([ebuild#561](https://github.com/embeddedos-org/ebuild/issues/561)) |
| ADR-201 says ebuild collects receipts in EP5, but the contract index does not list ebuild as an EC06 consumer | ADR-201 decision 1 table, EP5 row; contract index EC06 row (consumers: release reviewers, embeddedos-stack, portals) | EI02 ([embeddedos-stack#67](https://github.com/embeddedos-org/embeddedos-stack/issues/67)) |
| Test and simulation results are not typed evidence records | `ebuild/cli/golden_path.py` writes `sim.log`; `ebuild test` prints counts | EI04 ([EoSim#191](https://github.com/embeddedos-org/EoSim/issues/191)), EI22 ([ebuild#572](https://github.com/embeddedos-org/ebuild/issues/572)) |
| Root `sbom.json` is hand-maintained and names version 0.1.0 for every component, while the package is 3.0.1 | `sbom.json`; `pyproject.toml` | EB:B01 ([ebuild#556](https://github.com/embeddedos-org/ebuild/issues/556)) |
| Gate and receipt verdicts are not persisted as evidence records | `ebuild/validation/receipts.py` returns `ReceiptVerdict` and prints it; no file is written | EB:B02a ([ebuild#156](https://github.com/embeddedos-org/ebuild/issues/156)) |
| flow F24: no reviewed release intake and no separate signer between the CI candidate and publication | `.github/workflows/release.yml` (job `release` signs and publishes) | EB:B13 ([ebuild#563](https://github.com/embeddedos-org/ebuild/issues/563)) |
| flow F31: no negative test that a CI or agent identity cannot self-sign or self-approve | No such test under `tests/`; `tests/unit/test_release_workflow.py` checks triggers and staging only | EB:B13 |
| `.efw` production (EC16), eos and eBoot configuration (EC04) and the eos `sim.yaml` spec are not recorded for ebuild in the contract index | `ebuild/build/firmware_image.py`; `ebuild/eos_ai/eos_config_generator.py`; `ebuild/cli/golden_path.py` `_load_sim_target`; contract index | tracked in [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) (README gaps G-2, G-3, G-7) |
| Bench programming and model-provider requests have no flow-matrix row | `ebuild/firmware/flash.py`; `ebuild/eos_ai/llm_integration.py`; `flow-matrix.csv` | tracked in [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) (README gaps G-4, G-5) |
