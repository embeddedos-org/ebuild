# ebuild: Data flow

- Status: Proposed
- Last verified against: master at d30ae52
- Organisation design: EoS v10.2.1 (`.github/docs/ecosystem/`)

## Data objects and formats

| Object | Format | Producer | Consumer | Cross-repository contract | Path or code |
| --- | --- | --- | --- | --- | --- |
| `build.yaml` | YAML: `project`, `targets`, `toolchain`, `packages` | Project author | `load_config` | EC01 (with `eos.yaml`) | `ebuild/core/config.py`; example `examples/hello_world/build.yaml` |
| `eos.yaml` | YAML; `system.board` written by `configure --board` | Project author, `ebuild new`, `ebuild configure` | `build`, `sim`, generators | EC01 | `ebuild/cli/commands.py` (`_record_board_selection`), `ebuild/cli/golden_path.py`; templates `ebuild/templates/*/eos.yaml.template` |
| `ebuild.lock` | YAML: `lockfile_version: 1`, `packages.<name>.{version, url, checksum, build}` | `ebuild install`, `ebuild add` | Package resolver | Project lock under EB:B03 and ADR-202 | `ebuild/packages/lockfile.py` |
| Package recipe | YAML: name, version, URL, SHA-256 checksum, build system | Shipped, project-local `recipes/`, remote index | Registry and fetcher | None | `ebuild/recipes/*.yaml`, `ebuild/packages/recipe.py` |
| Remote package index | JSON and recipes cached under `~/.ebuild/index/` | Index URL (empty default) | `update-index`, `search` | None | `ebuild/packages/index_sync.py` |
| Repository cache config | `~/.ebuild/config.yaml`, clones under `~/.ebuild/repos/<name>/` | `ebuild setup`, `ebuild repos` | Generators, `sim`, `integration` | Pins under EB:B01 | `ebuild/deps/manager.py`, `ebuild/deps/__init__.py` |
| Build outputs | `build.ninja`, `compile_commands.json`, binaries under `_build/` | Ninja backend, native tools | Developer, `test` | EC05 (target) | `ebuild/build/ninja_backend.py` |
| Package build tree | `_build/packages/<name>-<version>/{src,build,install,.built,build.log}` | Package builder | Ninja backend (include and lib paths) | None | `ebuild/packages/cache.py` |
| Hardware inputs | Text, KiCad, Eagle, BOM CSV | Hardware author | `analyze`, `pipeline --hardware`, `generate-project` | EC03, EC04 (target) | `ebuild/eos_ai/kicad_parser.py`, `ebuild/eos_ai/eagle_parser.py`, `ebuild/eos_ai/eos_hw_analyzer.py`; samples `hardware/board/`, `samples/eos_reference_board.kicad_pcb` |
| Generated configuration | `board.yaml`, `boot.yaml`, `build.yaml`, `eos_product_config.h`, `eboot_flash_layout.h` | `analyze`, `pipeline`, `generate-board`, `generate-boot` | eos and eBoot builds | EC04 (target) | `ebuild/eos_ai/eos_config_generator.py`, `ebuild/eos_ai/eos_boot_integrator.py` |
| Hardware validation receipt and bundle | JSON receipt plus bundle directory; pin (commit, contract version, schema digest, bundle digest) from the consumer | ePhysicalAI-PCB-Hardware-Designs | `receipts validate`, `HardwareGenerationGate` | EC03 | `ebuild/validation/receipts.py`, `ebuild/eos_ai/hardware_contract.py` |
| eFirmware image | `.efw` via eFirmware `efwtool` | `ebuild package` | Device programming, EoSim | EC16 (eBoot and eFirmware own the format) | `ebuild/build/firmware_image.py` |
| Simulation log | Text, `_build/sim/sim.log` | `ebuild sim` | Developer, CI | Not EC06 evidence (EI04) | `ebuild/cli/golden_path.py` |
| QEMU boot log | Text, `boot-<arch>.log` in the build directory | `ebuild qemu` | Developer, CI | Not EC06 evidence | `ebuild/cli/integration.py` |
| Environment report | JSON list of `{name, status, detail, fix}` from `doctor --json` | `ebuild doctor` | CI, EoStudio | EC02 host part (target) | `ebuild/cli/commands.py`, `ebuild/system/doctor.py` |
| Model registry | JSON `.ebuild/models.json` in the working directory | `ebuild model register/pin/verify` | `ebuild model list/show` | EC11 (eAI, target under EI21) | `ebuild/cli/commands.py` (`_models_registry_path`) |
| SDK and deliverable | Directory tree; ZIP | `ebuild sdk`, `package-deliverable` | Developer | None | `ebuild/sdk_generator.py`, `ebuild/deliverable_packager.py` |
| Release artifacts | Wheel, sdist, `SHA256SUMS.txt`, `sbom.cdx.json`, `sbom.spdx.json`, `*.sig.bundle`, cross-compiled `.tar.gz` | `release.yml` | GitHub release, PyPI | EC07 (target) | `.github/workflows/release.yml` |
| Static SBOM file | CycloneDX JSON committed at the root | Hand-maintained | Readers | Not generated | `sbom.json` |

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
  VER --> VERD["AUTHORIZED or denial reasons"]
  BIN --> EFW["ebuild package: .efw via efwtool"]
  BIN --> SIM["ebuild sim: sim.log"]
  BIN --> TEST["ebuild test: runner counts"]
```

## Persistence

- **Project directory.** `build.yaml`, `eos.yaml`, `ebuild.lock`, the build directory (default `_build`, `_build/sim` for `sim`, `_integration_build` for `qemu` and `integration`) and `.ebuild/models.json` (`ebuild/cli/commands.py`, `ebuild/cli/integration.py`, `ebuild/cli/golden_path.py`).
- **User home.** `~/.ebuild/config.yaml`, `~/.ebuild/repos/`, `~/.ebuild/index/` (`ebuild/deps/__init__.py`, `ebuild/deps/manager.py`, `ebuild/packages/index_sync.py`).
- **CI artifacts.** `ci.yml` uploads the wheel as `ebuild-wheel` with 90-day retention; `release.yml` passes wheels and cross artifacts between jobs. There is no evidence store; EI18 names one at organisation level.
- **Nothing is written to a database or a remote service by ebuild itself.** The optional LLM client in `ebuild/eos_ai/llm_integration.py` sends prompts to a configured HTTP endpoint (Ollama on `localhost:11434` by default) when the user selects it.

## Provenance and evidence records produced

- **Package provenance.** `ebuild.lock` records version, URL and SHA-256 checksum per package; the fetcher verifies the checksum on download (`ebuild/packages/fetcher.py`).
- **Vendored-source provenance.** `core/UPSTREAM.yaml` pins `core/eos` and `core/eboot` to full commits with a grandfathered `baseline_drift` (41 and 46); `scripts/check_vendor_drift.py` compares the snapshots in `vendor-drift.yml`. `layers/*` has no pin.
- **Hardware authorization verdict.** `HardwareReceiptVerifier` returns structured `VerificationResult` with `DigestEvidence`, `GateEvidence` and `DenialEvidence` (`ebuild/eos_ai/hardware_contract.py`); `receipts validate` prints `AUTHORIZED <product>` or denial reasons. Neither is written to a file.
- **Release provenance.** `release.yml` defines SHA-256 checksums, CycloneDX and SPDX SBOMs and Sigstore keyless signature bundles. No tag run of `release.yml` has produced them for v3.0.x (see [EXECUTION-FLOW.md](EXECUTION-FLOW.md)).
- **Test and simulation results** are console output and log files; ebuild produces no typed receipt (EC06) and no ADR-208 evidence record.

## Current state

ebuild's data model is file based and local: YAML in, native build outputs and logs out. One lock file exists (`ebuild.lock`) and covers C packages only. The only cross-repository contract implemented on the consumer side is EC03. There is no `project.yaml`, no plan or task record (EC05), no consumption of `stack.lock` (EC08) or component manifests (EC07), and no EC02 registry in this repository (`ls registry` fails; the seeds live in the organisation design package).

## Target state (v10.2.1)

- **EC01 envelope (EB:B03, ADR-202).** `build.yaml` and `eos.yaml` keep their semantics; `build.yaml` gains a `schema:` discriminator and unknown-key warnings; an optional `project.yaml` references native files; there is one project lock (whether `ebuild.lock` itself or a rename) that references the composer `stack.lock` digest, and `release.json` references both. No third configuration file and no second lock.
- **EC05 plan and task records (EB:B07).** Immutable task DAG with declared inputs, outputs, tool and environment locks, timeout, authorization class and native result.
- **EC02 registry (EB:B06).** A record schema (owner, evidence, checked_at, licence, score) into which the two seed files migrate; catalogued never means supported.
- **EC06 receipts (ADR-208, EI04, EI22).** `ebuild sim` results are labelled as QEMU stand-in results, not EoSim evidence; an ebuild-to-EoSim connector passes the built image and fixture metadata to EoSim, which issues the receipts.
- **EC07 and EC08 (EB:B13, EI06).** ebuild produces a component release record with a single version source, and consumes stack locks by commit SHA and digest.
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
