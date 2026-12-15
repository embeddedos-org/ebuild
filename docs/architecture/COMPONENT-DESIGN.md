# ebuild: Component design

- Status: Proposed
- Last verified against: master at d30ae52
- Organisation design: EoS v10.2.1 (`.github/docs/ecosystem/`)

This file is seeded by [architecture.md §3](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/architecture.md#3-engineering-plane-ebuild-and-eostudio) (adoption map). Ownership of every path is the single `*` rule in `CODEOWNERS`; named owners and backups per component are open decision OD-7, so the Owner column below says "CODEOWNERS `*`" until OD-7 is decided.

## Component table

| Component | Path | Responsibility | Plane (target) | Owner |
| --- | --- | --- | --- | --- |
| CLI | `ebuild/cli/commands.py`, `ebuild/cli/integration.py`, `ebuild/cli/golden_path.py`, `ebuild/__main__.py` | Click command group with 35 commands and groups; argument parsing; console output | EP0 | CODEOWNERS `*` |
| Logger | `ebuild/cli/logger.py` | Coloured `info`, `success`, `warning`, `error`, `step`, `header` output | EP0 | CODEOWNERS `*` |
| Project configuration | `ebuild/core/config.py` | Load and validate `build.yaml` into `ProjectConfig`, `TargetConfig`, `ToolchainConfig`; raise `ConfigError` | EP1 | CODEOWNERS `*` |
| Dependency graph | `ebuild/core/graph.py` | `DependencyGraph`: topological sort, cycle detection (`CycleError`) for targets and packages | EP2 | CODEOWNERS `*` |
| Scheduler | `ebuild/core/scheduler.py` | `run_graph`: runs independent graph nodes concurrently on a thread pool; skip and failure callbacks | EP3 | CODEOWNERS `*` |
| Backend dispatcher | `ebuild/build/dispatch.py` | `detect_backend` and `BackendDispatcher` for CMake, Make, Meson, Cargo, Kbuild; Ninja command lookup | EP4 | CODEOWNERS `*` |
| Ninja backend | `ebuild/build/ninja_backend.py`, `ebuild/build/recreate_archive.py` | Generate `build.ninja` and `compile_commands.json` from `build.yaml` targets | EP4 | CODEOWNERS `*` |
| Toolchains | `ebuild/build/toolchain.py` | `PREDEFINED_TOOLCHAINS` and compiler resolution | EP2 | CODEOWNERS `*` |
| Firmware image and footprint | `ebuild/build/firmware_image.py`, `ebuild/build/footprint.py`, `ebuild/build/layout.py` | Assemble eFirmware `.efw` images through `efwtool`; size reports | EP4, EP6 | CODEOWNERS `*` |
| Package system | `ebuild/packages/` (`registry.py`, `repository.py`, `recipe.py`, `resolver.py`, `fetcher.py`, `builder.py`, `cache.py`, `lockfile.py`, `index_sync.py`, `profiles.py`) | Recipe discovery, version resolution, download with SHA-256 check, package build, `ebuild.lock`, remote index cache | EP2, EP3 | CODEOWNERS `*` |
| Shipped recipes | `ebuild/recipes/*.yaml` | Ten recipes (cJSON, FreeRTOS, littlefs, LVGL, lwIP, Mbed TLS, nanopb, TinyUSB, Unity, zlib) | EP2 | CODEOWNERS `*` |
| Repository cache | `ebuild/deps/manager.py`, `ebuild/deps/__init__.py` | Clone, cache, link and update eos, eBoot and eFirmware checkouts under `~/.ebuild/` | EP2 | CODEOWNERS `*` |
| Firmware and device tools | `ebuild/firmware/firmware.py`, `ebuild/firmware/flash.py` | `FirmwareBuilder` (Zephyr via `west build`, FreeRTOS, NuttX); flash tool wrappers (openocd, pyocd, nrfjprog, esptool, st-flash) | EP4 (build); device programming owner is EI21 | CODEOWNERS `*` |
| System images | `ebuild/system/rootfs.py`, `ebuild/system/kernel.py`, `ebuild/system/image.py` | Root filesystem, kernel and disk image assembly | EP4 | CODEOWNERS `*` |
| Environment doctor | `ebuild/system/doctor.py` | Read-only host checks with `ok`, `missing`, `warn` status and a fix hint | EP0, EP1 | CODEOWNERS `*` |
| Hardware analysis and generators | `ebuild/eos_ai/eos_hw_analyzer.py`, `kicad_parser.py`, `eagle_parser.py`, `component_db.py`, `eos_project_generator.py`, `eos_config_generator.py`, `eos_boot_integrator.py`, `eos_validator.py`, `llm_integration.py` | Parse text, KiCad, Eagle and BOM input; generate board, boot and build YAML and C headers; optional LLM assist | EP1, EP4 | CODEOWNERS `*` |
| Hardware validation gate | `ebuild/eos_ai/hardware_gate.py`, `ebuild/eos_ai/hardware_verifier.py`, `ebuild/eos_ai/hardware_contract.py` | `HardwareGenerationGate.authorize` and `authorize_and_generate` over `HardwareReceiptVerifier` (EC03) | EP2, EP5 | CODEOWNERS `*` |
| Receipt validation command | `ebuild/validation/receipts.py` | `validate_receipts` behind `ebuild receipts validate`; separate implementation from `HardwareReceiptVerifier` | EP5 | CODEOWNERS `*` |
| SDK and deliverables | `ebuild/sdk_generator.py`, `ebuild/deliverable_packager.py`, `sdk/` | Target SDK generation (toolchain file, sysroot, eBoot board config); deliverable ZIP | EP6 | CODEOWNERS `*` |
| Plugins | `ebuild/plugins/__init__.py`, `ebuild/plugins/base.py` | `PluginBase` hooks and entry-point discovery for group `ebuild.plugins` | EP0 extension | CODEOWNERS `*` |
| Hashing | `ebuild/hashing.py` | `sha256_file`, shared by CLI, packages and validation | Cross-cutting | CODEOWNERS `*` |
| Templates | `ebuild/templates/` | Six project templates used by `new` and `init` | EP1 | CODEOWNERS `*` |
| Vendored components | `core/eos`, `core/eboot`, `layers/eai`, `layers/eni`, `layers/eipc`, `layers/eosuite`, `CMakeLists.txt` | Snapshots of other organisation repositories, built by the top-level CMake project | Not an ebuild responsibility in the target (EB:B01, eos ADR-019) | CODEOWNERS `*` |
| Helper scripts | `scripts/check_vendor_drift.py`, `tools/cad_pipeline.py`, `tools/golden-path-time.py` | Vendor drift guard; KiCad annotation to linker script, DTS and recipe; golden-path timing | Cross-cutting | CODEOWNERS `*` |

## Public interfaces

**Command line.** `ebuild --help` at d30ae52 lists: `add`, `analyze`, `build`, `clean`, `configure`, `doctor`, `firmware`, `flash`, `generate-board`, `generate-boot`, `generate-project`, `info`, `init`, `install`, `integration`, `list-packages`, `model` (group: `register`, `list`, `pin`, `verify`, `show`), `models`, `monitor`, `new`, `package`, `package-deliverable`, `pipeline`, `platforms` (group: `list`), `qemu`, `quantize`, `receipts` (group: `validate`), `repos` (group: `status`, `update`, `set-url`, `set-branch`, `link`, `unlink`), `sdk`, `search`, `setup`, `sim`, `system`, `test`, `update-index`. `tests/unit/test_documented_commands_exist.py` and `tests/unit/test_integration_commands_registered.py` check command registration.

**Python API.** The package has no documented stable API. Interfaces used across modules and by tests:

| Interface | Path | Shape |
| --- | --- | --- |
| `load_config(path) -> ProjectConfig` | `ebuild/core/config.py` | Raises `ConfigError` |
| `DependencyGraph`, `build_dependency_graph(targets)` | `ebuild/core/graph.py` | Raises `CycleError` |
| `run_graph(graph, fn, jobs, on_skip, on_failure)` | `ebuild/core/scheduler.py` | Raises `SchedulerError` |
| `BackendDispatcher(source_dir, build_dir)` | `ebuild/build/dispatch.py` | `configure`, `build`; raises `UnknownBackendError` |
| `HardwareGenerationGate().authorize(request)` and `.authorize_and_generate(request, generate)` | `ebuild/eos_ai/hardware_gate.py` | Returns `VerificationResult`; raises `GenerationDenied` |
| `validate_receipts(receipt, bundle_dir, pin) -> ReceiptVerdict` | `ebuild/validation/receipts.py` | `authorized`, `reasons`, `product_id` |
| `PluginBase` | `ebuild/plugins/base.py` | Lifecycle hooks with `BuildContext` and `BuildResult` |

**Downstream consumer.** EoStudio's `ebuild_backend.py` calls the CLI (contract index, EC13). No conformance fixture for that consumer exists in this repository.

## Component diagram

```mermaid
flowchart TB
  subgraph EP0["EP0 experience"]
    CLI["cli/commands.py, integration.py, golden_path.py"]
    LOG["cli/logger.py"]
    DOC["system/doctor.py"]
  end
  subgraph EP1["EP1 intent"]
    CFG["core/config.py: build.yaml"]
    EOSY["eos.yaml (system.board)"]
    TPL["templates/"]
    HWA["eos_ai analyzers and generators"]
  end
  subgraph EP2["EP2 planning"]
    GRAPH["core/graph.py"]
    TC["build/toolchain.py"]
    PKG["packages/: registry, resolver, lockfile"]
    DEPS["deps/manager.py: ~/.ebuild/repos"]
    GATE["eos_ai/hardware_gate.py + hardware_verifier.py"]
  end
  subgraph EP3["EP3 execution"]
    SCHED["core/scheduler.py"]
    FETCH["packages/fetcher.py, builder.py, cache.py"]
  end
  subgraph EP4["EP4 backends"]
    DISP["build/dispatch.py"]
    NINJA["build/ninja_backend.py"]
    FW["firmware/firmware.py: west, FreeRTOS, NuttX"]
    SYS["system/: rootfs, kernel, image"]
  end
  subgraph EP5["EP5 verification"]
    TEST["ebuild test"]
    SIM["ebuild sim: QEMU stand-in"]
    RCPT["validation/receipts.py"]
  end
  subgraph EP6["EP6 delivery"]
    EFW["build/firmware_image.py: efwtool"]
    SDK["sdk_generator.py, deliverable_packager.py"]
  end
  CLI --> CFG
  CLI --> DOC
  CFG --> GRAPH
  GRAPH --> SCHED
  PKG --> FETCH
  SCHED --> FETCH
  CLI --> DISP
  CLI --> NINJA
  CLI --> FW
  CLI --> SYS
  CLI --> TEST
  CLI --> SIM
  CLI --> RCPT
  CLI --> EFW
  CLI --> SDK
  HWA --> SDK
  GATE -.->|"no caller in ebuild/ yet (EB:B02a)"| HWA
```

## Extension points

- **Plugins.** `pyproject.toml` declares the entry-point group `[project.entry-points."ebuild.plugins"]` with no entries. `ebuild/plugins/__init__.py` defines `discover_plugins`, `notify_pre_build`, `notify_post_build`, `notify_package_resolve`, `notify_hardware_analyze` and `register_plugin_commands`; at d30ae52 no module under `ebuild/cli/` calls them (search: `rg discover_plugins ebuild/cli` returns nothing), and `tests/unit/test_plugins.py` exercises them directly. `llms-full.txt` line 146 states that the CLI loads plugins at startup; that statement is not verified against the code.
- **Recipes.** Project-local `recipes/` take precedence over shipped `ebuild/recipes/`, then the cached remote index (`README.md`, "Features"; `ebuild/packages/registry.py`).
- **Templates and boards.** New templates go under `ebuild/templates/`; the board guide is [`docs/guides/adding_a_board.md`](../guides/adding_a_board.md).
- **Build backends.** Adding a backend means editing `ebuild/build/dispatch.py`; there is no adapter interface yet.

## Current state

- The code base maps onto the planes as shown above, but the planes are not separate modules; most orchestration lives in `ebuild/cli/commands.py` (3,656 lines).
- `HardwareGenerationGate` and `HardwareReceiptVerifier` exist and are tested (`tests/unit/test_hardware_validation_gate.py`); `ebuild/validation/receipts.py` states its own scope as "the verifier and its CLI exist and are tested, but generation does NOT call them yet".
- `ebuild/core/graph.py` and `ebuild/core/scheduler.py` order and run targets and packages inside one build; they are not the cross-component task DAG of EC05.
- `ebuild/packages/cache.py` tracks built packages with a `.built` marker per package directory; it is not a content-addressed cache (architecture.md §3).
- `detect_backend` in `ebuild/build/dispatch.py` returns the first match in a fixed order (CMake, Meson, Cargo, Kbuild, Make, then Ninja).

## Target state (v10.2.1)

- **Adapter boundary (EB:B05).** A new `BackendAdapter` interface with read-only `probe`, `capabilities`, `inspect`, `plan`, `collect` and `diagnose`. Inspection never executes project scripts; planned tasks declare argv, cwd, inputs, outputs, tools, environment, limits, timeout, authorization class and expected result. Unknown required capabilities fail; optional ones report "unsupported". The `ebuild.plugins` group is either populated and loaded or documented as unused. `ebuild/firmware/firmware.py` is named the authoritative Zephyr adapter; the eos C `zephyr_backend` is a separate path.
- **Read-only import (EB:B04).** New commands `detect`, `import --dry-run/--apply`, `plan --json`, `artifacts list`, `release --dry-run` and the option `doctor --target`, each shipped only after compatibility tests. `--backend auto` reports ambiguity instead of taking the first match.
- **Cross-component DAG and cache (EB:B07, EC05).** Component-level tasks with cycle, duplicate-output, cancellation and timeout handling; an action key binding tool, lock, source and environment digests; staging and atomic promotion; protected outputs re-authorized before cache materialization.
- **Protected generation (EB:B02a, EB:B02b, ADR-205).** Every protected entry point inventoried in EB:B02a calls the gate before any callback or cache restore, and rights and scope admission (EI03) is checked after the gate passes.
- **Boundaries (EI21).** `integration`/`repos` move toward embeddedos-stack, `model`/`quantize` toward eAI; one owner is named for device programming among eBoot `eflash.py`, `ebuild flash` and `eosim hil flash`.
- **EP0 contract.** One plan, result and diagnostic contract shared by the CLI, EoStudio and CI, with a conformance fixture for EoStudio `ebuild_backend.py` (architecture.md §3, EC13).

## Gaps

| Gap | Evidence | Tracked by |
| --- | --- | --- |
| No `BackendAdapter` interface; backends are hard-coded in the dispatcher | `ebuild/build/dispatch.py` (`TIER_1`, `TIER_2`, `TIER_3`, `BackendDispatcher`) | EB:B05 ([ebuild#560](https://github.com/embeddedos-org/ebuild/issues/560)) |
| `ebuild.plugins` group declared but empty and plugin discovery not called by the CLI; `llms-full.txt` says plugins load at startup | `pyproject.toml`; `ebuild/plugins/__init__.py`; `llms-full.txt` line 146 | EB:B05 |
| `HardwareGenerationGate` has no caller in the `ebuild` package outside its own module | `rg HardwareGenerationGate ebuild` matches only `ebuild/eos_ai/hardware_gate.py`; `ebuild/validation/receipts.py` module docstring | EB:B02a ([ebuild#156](https://github.com/embeddedos-org/ebuild/issues/156)) |
| Two independent EC03 consumer implementations: `HardwareReceiptVerifier` (gate) and `validate_receipts` (`receipts validate`); EC03 names only the gate and `HardwareReceiptVerifier` | `ebuild/eos_ai/hardware_verifier.py`; `ebuild/validation/receipts.py` imports neither the contract module nor the verifier | [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) |
| `--backend auto` takes the first match instead of reporting ambiguity | `ebuild/build/dispatch.py` `detect_backend` | EB:B04 ([ebuild#559](https://github.com/embeddedos-org/ebuild/issues/559)) |
| New Journey A commands (`detect`, `import`, `plan --json`, `artifacts list`, `release --dry-run`, `doctor --target`) do not exist | `ebuild --help` at d30ae52 | EB:B04 |
| No cross-component task DAG or content-addressed cache | `ebuild/core/scheduler.py`; `ebuild/packages/cache.py` | EB:B07 ([ebuild#562](https://github.com/embeddedos-org/ebuild/issues/562)) |
| No conformance fixture for the EoStudio CLI consumer | No test under `tests/` runs EoStudio `ebuild_backend.py`; the only mention is a docstring in `tests/unit/test_documented_commands_exist.py` | EI07 ([EoStudio#149](https://github.com/embeddedos-org/EoStudio/issues/149)) |
