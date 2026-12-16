# ebuild: Component design

- Status: Proposed
- Last verified against: master at d30ae52
- Organisation design: EoS v10.2.1 (`.github/docs/ecosystem/`)

This file is seeded by [architecture.md §3](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/architecture.md#3-engineering-plane-ebuild-and-eostudio) (adoption map). Ownership of every path is the single `*` rule in `CODEOWNERS`; named owners and backups per component are open decision OD-7, so the Owner column below says "CODEOWNERS `*`" until OD-7 is decided.

The repository has 32 top-level subsystems at d30ae52 (coverage audit in [README.md](README.md#subsystem-coverage)). Each one has its own subsection under [Subsystems](#subsystems); the component table gives the one-line view. Line counts are from `wc -l` at d30ae52 and only indicate size.

## Component table

| Component | Path | Responsibility | Plane (target) | Owner |
| --- | --- | --- | --- | --- |
| CLI | `ebuild/cli/commands.py`, `ebuild/cli/integration.py`, `ebuild/cli/golden_path.py`, `ebuild/__main__.py` | Click command group with 35 commands and groups; argument parsing; console output | EP0 | CODEOWNERS `*` |
| Logger | `ebuild/cli/logger.py` | Coloured `info`, `success`, `warning`, `error`, `step`, `header` output | EP0 | CODEOWNERS `*` |
| Project configuration | `ebuild/core/config.py` | Load and validate `build.yaml` into `ProjectConfig`, `TargetConfig`, `ToolchainConfig`; raise `ConfigError` | EP1 | CODEOWNERS `*` |
| Dependency graph | `ebuild/core/graph.py` | `DependencyGraph`: topological sort, cycle detection (`CycleError`) for targets and packages | EP2 | CODEOWNERS `*` |
| Scheduler | `ebuild/core/scheduler.py` | `run_graph`: runs independent graph nodes concurrently on a thread pool; skip and failure callbacks | EP3 | CODEOWNERS `*` |
| Backend dispatcher | `ebuild/build/dispatch.py` | `detect_backend` and `BackendDispatcher` for CMake, Make, Meson, Cargo, Kbuild; Ninja command lookup | EP4 | CODEOWNERS `*` |
| Ninja backend | `ebuild/build/ninja_backend.py`, `ebuild/build/recreate_archive.py`, `ebuild/build/layout.py` | Generate `build.ninja` and `compile_commands.json` from `build.yaml` targets | EP4 | CODEOWNERS `*` |
| Toolchains | `ebuild/build/toolchain.py` | `resolve_toolchain` and compiler driver resolution | EP2 | CODEOWNERS `*` |
| Firmware image and footprint | `ebuild/build/firmware_image.py`, `ebuild/build/footprint.py` | Assemble eFirmware `.efw` images through `efwtool`; size reports and board budgets | EP4, EP6 | CODEOWNERS `*` |
| Package system | `ebuild/packages/` (`registry.py`, `repository.py`, `recipe.py`, `resolver.py`, `fetcher.py`, `builder.py`, `cache.py`, `lockfile.py`, `index_sync.py`, `profiles.py`) | Recipe discovery, version resolution, download with SHA-256 check, package build, `ebuild.lock`, remote index cache | EP2, EP3 | CODEOWNERS `*` |
| Shipped recipes | `ebuild/recipes/*.yaml` | Ten recipes (cJSON, FreeRTOS, littlefs, LVGL, lwIP, Mbed TLS, nanopb, TinyUSB, Unity, zlib) | EP2 | CODEOWNERS `*` |
| Repository cache | `ebuild/deps/manager.py`, `ebuild/deps/__init__.py` | Clone, cache, link and update eos, eBoot and eFirmware checkouts under `~/.ebuild/` | EP2 | CODEOWNERS `*` |
| Firmware and device tools | `ebuild/firmware/firmware.py`, `ebuild/firmware/flash.py` | `FirmwareBuilder` (Zephyr via `west build`, FreeRTOS, NuttX, generic CMake); flash tool wrappers (openocd, pyocd, nrfjprog, esptool, st-flash) | EP4 (build); device programming owner is EI21 | CODEOWNERS `*` |
| System images | `ebuild/system/rootfs.py`, `ebuild/system/kernel.py`, `ebuild/system/image.py` | Root filesystem, kernel and disk image assembly | EP4 | CODEOWNERS `*` |
| Environment doctor | `ebuild/system/doctor.py` | Read-only host checks with `ok`, `missing`, `warn` status and a fix hint | EP0, EP1 | CODEOWNERS `*` |
| Hardware analysis and generators | `ebuild/eos_ai/` (`eos_hw_analyzer.py`, `kicad_parser.py`, `eagle_parser.py`, `component_db.py`, `eos_project_generator.py`, `eos_config_generator.py`, `eos_boot_integrator.py`, `eos_validator.py`, `llm_integration.py`, `prompts/`) | Parse text, KiCad, Eagle and BOM input; generate board, boot and build YAML and C headers; optional LLM assist | EP1, EP4 | CODEOWNERS `*` |
| Hardware validation gate | `ebuild/eos_ai/hardware_gate.py`, `ebuild/eos_ai/hardware_verifier.py`, `ebuild/eos_ai/hardware_contract.py` | `HardwareGenerationGate.authorize` and `authorize_and_generate` over `HardwareReceiptVerifier` (EC03) | EP2, EP5 | CODEOWNERS `*` |
| Receipt validation command | `ebuild/validation/receipts.py` | `validate_receipts` behind `ebuild receipts validate`; separate implementation from `HardwareReceiptVerifier` | EP5 | CODEOWNERS `*` |
| SDK and deliverables | `ebuild/sdk_generator.py`, `ebuild/deliverable_packager.py` | Target SDK generation (toolchain file, sysroot, eBoot board config); deliverable ZIP | EP6 | CODEOWNERS `*` |
| Plugins | `ebuild/plugins/__init__.py`, `ebuild/plugins/base.py` | `PluginBase` hooks and entry-point discovery for group `ebuild.plugins` | EP0 extension | CODEOWNERS `*` |
| Hashing | `ebuild/hashing.py` | `sha256_file`, shared by CLI, packages and validation | Cross-cutting | CODEOWNERS `*` |
| Templates | `ebuild/templates/` | Six project templates used by `new` and `init` | EP1 | CODEOWNERS `*` |
| Header-only SDK | `sdk/include/eos_sdk.h`, `sdk/README.md` | Single-header declaration of eos APIs, version 0.1.0 | No placement in the design (gap below) | CODEOWNERS `*` |
| Vendored eos | `core/eos` | Snapshot of the eos repository pinned in `core/UPSTREAM.yaml` | Not an ebuild responsibility in the target (EB:B01, eos ADR-019) | CODEOWNERS `*` |
| Vendored eBoot | `core/eboot` | Snapshot of the eBoot repository pinned in `core/UPSTREAM.yaml` | As above | CODEOWNERS `*` |
| Vendored layers | `layers/eai`, `layers/eni`, `layers/eipc`, `layers/eosuite` | Copies of eAI, eNI, eIPC and eApps (eosuite) trees, no pin | As above | CODEOWNERS `*` |
| Top-level CMake build | `CMakeLists.txt` | Build vendored or cached eos and eBoot, optional layers (`EOS_WITH_*`) | Not an ebuild responsibility in the target (EB:B01) | CODEOWNERS `*` |
| Test suites | `tests/`, `tests_backup/`, `run_all_tests.py`, `pytest.ini`, `.coveragerc`, `codecov.yml` | Python unit, CLI, functional, performance and simulation tests | EP5 (ebuild's own verification) | CODEOWNERS `*` |
| CI and release workflows | `.github/workflows/*.yml` | 15 workflow files (see [EXECUTION-FLOW.md](EXECUTION-FLOW.md)) | Catalog cluster Build/SDK/CI | CODEOWNERS `*` |
| Helper scripts and tools | `scripts/check_vendor_drift.py`, `tools/cad_pipeline.py`, `tools/golden-path-time.py` | Vendor drift guard; KiCad annotation to linker script, DTS, recipe and toolchain file; golden-path timing | Cross-cutting | CODEOWNERS `*` |
| Examples | `examples/` | Seven sample projects used by docs | EP1 fixtures | CODEOWNERS `*` |
| Hardware intake samples | `hardware/`, `samples/` | Sample board descriptions, a KiCad schematic and a KiCad PCB for the analyzer and `tools/cad_pipeline.py` | No placement in the design (gap below) | CODEOWNERS `*` |
| Documentation | `docs/`, `mkdocs.yml` | Guides, wiki, book, compliance and certification documents, site, quantize decisions, legacy `docs/architecture.md` | Reconciled in [README.md](README.md#repository-local-adrs-and-design-documents) | CODEOWNERS `*` |
| Agent and process documents | `.ai/`, `AGENTS.md`, `CLAUDE.md`, `ORCHESTRATION.md`, `MODES.md`, `MEMORY.md`, `HANDOFF.md`, `TASKS.md`, `VERIFY.md`, `QUALITY.md`, `TESTING.md`, `llms.txt`, `llms-full.txt` | Instructions for coding agents and contributors | Process, not product design | CODEOWNERS `*` |
| Packaging and distribution | `pyproject.toml`, `install.sh`, `install.bat`, `Dockerfile`, `sbom.json`, `CITATION.cff`, `CHANGELOG.md` | Wheel metadata, installers, container recipe, static SBOM | EP6 (ebuild's own release) | CODEOWNERS `*` |
| Promotional media | `promo/`, `docs/videos/ebuild_marketing.mp4`, `docs/site/` | Video scene and audio generation; product page | Not placed (outside the engineering planes) | CODEOWNERS `*` |
| Repository policy and contributor files | `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `SECURITY-STANDARDS.md`, `CODEOWNERS`, `.github/PULL_REQUEST_TEMPLATE.md`, `.gitmessage`, `codecov.yml`, `.coveragerc`, `.yamllint.yml`, `demo.md` | Contribution, review and disclosure rules; coverage and lint configuration; a short walkthrough | Process, not product design | CODEOWNERS `*` |

## Public interfaces

**Command line.** `ebuild --help` at d30ae52 lists 35 entries (enumerated from `cli.commands` with the package imported from the d30ae52 tree): `add`, `analyze`, `build`, `clean`, `configure`, `doctor`, `firmware`, `flash`, `generate-board`, `generate-boot`, `generate-project`, `info`, `init`, `install`, `integration`, `list-packages`, `model` (group: `register`, `list`, `pin`, `verify`, `show`), `models`, `monitor`, `new`, `package`, `package-deliverable`, `pipeline`, `platforms` (group: `list`), `qemu`, `quantize`, `receipts` (group: `validate`), `repos` (group: `status`, `update`, `set-url`, `set-branch`, `link`, `unlink`), `sdk`, `search`, `setup`, `sim`, `system`, `test`, `update-index`. `tests/unit/test_documented_commands_exist.py` and `tests/unit/test_integration_commands_registered.py` check command registration.

**Python API.** The package has no documented stable API. Interfaces used across modules and by tests:

| Interface | Path | Shape |
| --- | --- | --- |
| `load_config(path) -> ProjectConfig` | `ebuild/core/config.py` | Raises `ConfigError` |
| `DependencyGraph`, `build_dependency_graph(targets)` | `ebuild/core/graph.py` | Raises `CycleError` |
| `run_graph(graph, task, jobs, ...)` | `ebuild/core/scheduler.py` | Raises `SchedulerError` |
| `BackendDispatcher(source_dir, build_dir)` | `ebuild/build/dispatch.py` | `configure`, `build`, `clean`; raises `UnknownBackendError` |
| `NinjaBackend(...).generate()` | `ebuild/build/ninja_backend.py` | Writes `build.ninja` and `compile_commands.json` |
| `resolve_toolchain(toolchain_config) -> ResolvedToolchain` | `ebuild/build/toolchain.py` | Raises `ToolchainError` |
| `PackageResolver.resolve`, `PackageFetcher.fetch`, `PackageBuilder.build`, `Lockfile.lock` | `ebuild/packages/` | Raise `ResolveError`, `FetchError`, `BuildError`, `LockfileError` |
| `DepsManager().get_repo_path(name, project_dir)` | `ebuild/deps/manager.py` | Six-step resolution chain (see the repository cache subsection) |
| `HardwareGenerationGate().authorize(request)` and `.authorize_and_generate(request, generate)` | `ebuild/eos_ai/hardware_gate.py` | Returns `VerificationResult`; raises `GenerationDenied` |
| `validate_receipts(receipt, bundle_dir, pin) -> ReceiptVerdict` | `ebuild/validation/receipts.py` | `authorized`, `reasons`, `product_id` |
| `EosHardwareAnalyzer().interpret_file(path) -> HardwareProfile` | `ebuild/eos_ai/eos_hw_analyzer.py` | Also `interpret_text`, `interpret_bom`, `interpret_kicad`, `interpret_eagle`, `analyze_with_llm` |
| `generate_sdk(target, output_dir, hardware_file)` | `ebuild/sdk_generator.py` | Also `generate_sdk_from_profile`, `list_targets` |
| `PluginBase` | `ebuild/plugins/base.py` | Hooks `on_pre_build`, `on_post_build`, `on_package_resolve`, `on_hardware_analyze`, `register_commands` |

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
    SYS["system/: rootfs, image"]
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

## Subsystems

### CLI (`ebuild/cli/`)

| Aspect | Detail |
| --- | --- |
| Path | `ebuild/cli/commands.py` (3,656 lines), `ebuild/cli/integration.py` (743), `ebuild/cli/golden_path.py` (349), `ebuild/cli/logger.py` (82), `ebuild/__main__.py`, `ebuild/__init__.py` (`__version__`) |
| Responsibility | The single user and CI entry point; most orchestration lives in the command functions themselves |
| Public interface | Console script `ebuild = "ebuild.cli.commands:cli"` (`pyproject.toml`); Click group `cli` with `--version` and `-v/--verbose`; the 35 commands listed above. Options with fixed choices: `--backend` (`auto`, `cmake`, `make`, `meson`, `cargo`, `ninja`, `kbuild`), `system --format` (`raw`, `qcow2`, `tar`, `ext4`, `squashfs`), `firmware --rtos` (`zephyr`, `freertos`, `nuttx`, `generic`), `flash --tool` (`openocd`, `pyocd`, `nrfjprog`, `esptool`, `stflash`), `new --template` (six templates), `test --runner` (`auto`, `pytest`, `ctest`, `cargo`, `meson`, `make`), `quantize --format` (`int8`, `int16`) and `--target` (`cmsis-nn`, `esp-nn`, `aie`), `qemu --arch` (`x86_64`, `aarch64`, `riscv64`) |
| Internal structure | `commands.py` defines the group and 27 top-level commands and groups, plus helpers `_install_packages` (package graph through `run_graph`), `_resolve_backend_request`, `_record_board_selection`, `_run_pipeline_steps`, `_run_cmake_build`, `_generate_image`, `_run_native_tests`, `_ran_no_tests`, `_parse_test_counts`, `_format_subprocess_failure`, `_format_missing_tool`, `_models_registry_path`. At import it calls `register_commands` from `integration.py` (`integration`, `qemu`, `sdk`, `package-deliverable`, `models`) and from `golden_path.py` (`init`, `sim`, `platforms`), so both entry points see the same command set |
| Dependencies | click, pyyaml; every other `ebuild.*` package; native tools through `subprocess` |
| Tests | `tests/unit/test_documented_commands_exist.py`, `test_integration_commands_registered.py`, `test_golden_path_commands.py`, `test_golden_path.py`, `test_test_command.py`, `test_empty_test_run_is_not_a_pass.py`, `test_monitor_command.py`, `test_quantize_command.py`, `test_model_registry.py`, `test_lockfile_cli.py`, `test_add_and_summary.py`, `test_build_failure_output.py`, `test_toolchain_error_cli.py`, `test_new_scaffold.py`, `test_qemu_timeout_output.py`, `test_integration_collect_libraries.py`, `tests/unit/cli/`, `tests/ebuild/test_build_cli.py`, `test_cli_backend_resolution.py`, `test_build_dir_resolution.py`, `test_integration_initramfs_security.py` |
| Design placement | EP0 (architecture.md §3). EI21 assigns `integration` and `repos` toward embeddedos-stack, `model`, `models` and `quantize` toward eAI, and names one device-programming owner for `flash` |

```mermaid
flowchart LR
  ENTRY["ebuild console script or python -m ebuild"] --> GROUP["cli group in commands.py"]
  GROUP --> CORE["build, configure, clean, info, test, doctor"]
  GROUP --> PKGC["add, install, list-packages, search, update-index"]
  GROUP --> HW["analyze, pipeline, generate-board, generate-boot, generate-project"]
  GROUP --> DEV["firmware, flash, monitor, package, system"]
  GROUP --> REPO["setup, repos group"]
  GROUP --> MODEL["model group, quantize"]
  GROUP --> RC["receipts validate"]
  GROUP -->|"register_commands"| INTG["integration.py: integration, qemu, sdk, package-deliverable, models"]
  GROUP -->|"register_commands"| GP["golden_path.py: init, sim, platforms list"]
```

### Project configuration (`ebuild/core/config.py`)

| Aspect | Detail |
| --- | --- |
| Path | `ebuild/core/config.py` (378 lines) |
| Responsibility | Parse `build.yaml` into typed dataclasses |
| Public interface | `load_config(config_path) -> ProjectConfig`; dataclasses `ProjectConfig` (`name`, `version`, `targets`, `toolchain`, `packages`, `source_dir`, `backend`, `backend_config`, `system_config`, `flash_config`), `TargetConfig` (`name`, `target_type`, `sources`, `includes`, `cflags`, `ldflags`, `defines`, `depends`, `uses`), `ToolchainConfig` (`compiler`, `arch`, `prefix`, `target`, `sysroot`, `extra_cflags`, `extra_ldflags`), `PackageDep`; `ConfigError` |
| Internal structure | Accepts either a `project:` mapping or top-level `name`/`version`; reads `backend`, `backend_config`, `system`, `flash`, legacy `cmake` (merged into `backend_config`), `targets`, `toolchain`, `packages`; `_parse_target`, `_parse_toolchain`, `_format_yaml_error` |
| Dependencies | pyyaml |
| Tests | `tests/ebuild/test_config_validation.py`; indirectly every build test |
| Design placement | EP1; the `build.yaml` half of EC01. EB:B03 adds a `schema:` discriminator and unknown-key warnings |

### Dependency graph and scheduler (`ebuild/core/graph.py`, `ebuild/core/scheduler.py`)

| Aspect | Detail |
| --- | --- |
| Path | `ebuild/core/graph.py` (158 lines), `ebuild/core/scheduler.py` (213 lines) |
| Responsibility | Order targets and packages inside one build and run independent nodes concurrently |
| Public interface | `DependencyGraph`, `build_dependency_graph(targets)`, `CycleError`; `run_graph(graph, task, jobs=1, ...)`, `SchedulerError` |
| Internal structure | `run_graph` uses `concurrent.futures.ThreadPoolExecutor` with `FIRST_COMPLETED` waits; a failed node's dependants are skipped and reported through callbacks; problems are attached to the raised exception (`_attach_problems`) |
| Dependencies | Standard library only |
| Tests | `tests/unit/test_unit_core.py`, `tests/unit/test_scheduler.py` |
| Design placement | EP2 and EP3. Not the EC05 cross-component task DAG (EB:B07); architecture.md §3 names these files as the current homes for the target modules |

### Build backends (`ebuild/build/`)

| Aspect | Detail |
| --- | --- |
| Path | `ebuild/build/dispatch.py` (315 lines), `ninja_backend.py` (385), `toolchain.py` (176), `recreate_archive.py` (79), `layout.py` (42) |
| Responsibility | Choose and drive a native build system, or generate a Ninja build from `build.yaml` |
| Public interface | `detect_backend(source_dir)`, `BackendDispatcher.configure/build/clean`, `ninja_command()`, `UnknownBackendError`; `NinjaBackend.generate()`, `PackagePaths`, `escape_ninja_path`; `resolve_toolchain`, `ResolvedToolchain`, `ToolchainError`; `executable_output_path`; `recreate_archive.main(argv)` (archive helper used by generated Ninja rules) |
| Internal structure | Backends are grouped as `TIER_1 = {"make", "kbuild"}`, `TIER_2 = {"cmake", "meson"}`, `TIER_3 = {"cargo"}`; `CONFIGURE_BACKENDS` and `BUILD_BACKENDS` exclude `ninja`, which the CLI drives directly through `NinjaBackend`; `detect_backend` checks `CMakeLists.txt`, `meson.build`, `Cargo.toml`, `Kconfig`/`Kbuild`, `Makefile` in that order and falls back to `ninja`; `ninja_command` prefers a `ninja` binary on PATH and falls back to `python -m ninja` |
| Dependencies | ninja (PyPI), native CMake, Make, Meson, Cargo, Kbuild, C compilers |
| Tests | `tests/unit/test_backend_dispatch.py`, `test_dispatch.py`, `test_ninja_backend.py`, `test_ninja_command.py`, `test_recreate_archive_cli.py`, `test_shared_library_toolchain.py`, `test_toolchain_compiler_is_used.py`, `test_toolchain_target.py`, `tests/ebuild/test_dispatch.py`, `test_ninja_backend.py`, `test_backend_targets_precedence.py` |
| Design placement | EP4; the place where the `BackendAdapter` interface (EB:B05) will sit |

```mermaid
flowchart LR
  REQ["--backend or build.yaml backend"] --> RES{"auto?"}
  RES -->|"yes"| DET["detect_backend: CMake, Meson, Cargo, Kbuild, Make, else ninja"]
  RES -->|"no"| SEL["named backend"]
  DET --> DISP["BackendDispatcher.configure and build"]
  SEL --> DISP
  DET -->|"ninja"| NB["NinjaBackend.generate: build.ninja, compile_commands.json"]
  SEL -->|"ninja"| NB
  NB --> TC["resolve_toolchain: compiler, prefix, target, sysroot"]
  NB --> RUN["ninja -f build.ninja"]
  DISP --> NATIVE["native tool subprocess"]
```

### Firmware image and footprint (`ebuild/build/firmware_image.py`, `ebuild/build/footprint.py`)

| Aspect | Detail |
| --- | --- |
| Path | `ebuild/build/firmware_image.py` (151 lines), `ebuild/build/footprint.py` (320 lines) |
| Responsibility | Wrap eFirmware's `efwtool` to pack, verify and inspect `.efw` images; measure text, data and bss sizes and compare against a board budget |
| Public interface | `find_efwtool(repos_dir)`, `pack(efwtool, payload, output, ...)`, `verify`, `inspect`, `missing_tool_message`, `FirmwareImageError`; `measure(artifact)`, `Footprint`, `find_size_tool`, `board_capacity`, `format_report`, `over_budget`, `FootprintError`; CLI `package [--output] [--load] [--entry]` |
| Internal structure | `efwtool` is looked up in the eFirmware checkout under the repository cache; `footprint` runs the toolchain `size` tool and has a Mach-O path for macOS hosts |
| Dependencies | eFirmware `efwtool`; binutils `size` |
| Tests | `tests/unit/test_package_efw.py`, `test_efwtool_windows_exe.py`, `test_footprint.py` |
| Design placement | EP4 and EP6. The `.efw` format is EC16, owned by eBoot and eFirmware; the contract index does not list ebuild as a producer of EC16 images (gap below) |

### Package system (`ebuild/packages/`)

| Aspect | Detail |
| --- | --- |
| Path | `ebuild/packages/` (11 files, about 2,600 lines) |
| Responsibility | Find, resolve, download, build and lock third-party C packages declared in `build.yaml` |
| Public interface | `PackageRegistry` (`scan`, `get`, `list_packages`, `list_all_versions`), `create_registry`, `find_recipe_dirs`; `PackageRepository` (`search`, `info`, `load_index`, `export_index`); `PackageRecipe` (`name`, `version`, `url`, `checksum`, `build_system`, `dependencies`, `patches`, `configure_args`, `build_args`, `install_args`, `license`), `load_recipe`, `parse_recipe`; `PackageResolver.resolve`, `resolve_single`; `PackageFetcher.fetch`; `PackageBuilder.build`; `PackageCache` (`is_built`, `mark_built`, `invalidate`, `clean`); `Lockfile` (`load`, `save`, `lock`, `get_locked_entry`, `CHECKED_FIELDS`); `IndexSyncManager.sync`, `is_offline`; `BuildProfile`, `load_profile`, `resolve_profile` |
| Internal structure | Search order: project `recipes/`, shipped `ebuild/recipes/`, cached remote index (`find_recipe_dirs`); recipes accept build systems `cmake`, `autoconf`, `make`, `meson`, `custom`; `Lockfile.CHECKED_FIELDS` compares `url`, `checksum` and `build` against the recipe; the fetcher (`urllib`, `tarfile`, `zipfile`) streams to `.part` with a 30 s timeout and a 512 MB cap; the index sync has `DEFAULT_INDEX_URL = ""`, a 10 MB cap, a 10 s timeout and a 24 h cache TTL; `profiles.py` has no caller outside tests |
| Dependencies | pyyaml, `ebuild/hashing.py`, standard library; native build tools for `PackageBuilder` |
| Tests | `tests/unit/test_package_builder.py`, `test_package_build_log_order.py`, `test_package_registry.py`, `test_package_search.py`, `test_resolver.py`, `test_recipe_load_errors.py`, `test_recipe_null_version.py`, `test_recipe_scan_followups.py`, `test_registry_prerelease_order.py`, `test_index_sync.py`, `test_index_sync_corrupt_meta.py`, `test_index_sync_null_version.py`, `test_lockfile_cli.py`, `test_build_profiles.py`, `tests/ebuild/test_package_cache.py`, `test_package_fetcher.py`, `test_package_recipe.py`, `test_package_registry.py` |
| Design placement | Register F03 (package registry), F09 (dependency manager) and S2-26 (ePackage); EP2 and EP3; the project lock under EB:B03 |

```mermaid
flowchart LR
  BY["build.yaml packages"] --> RESV["PackageResolver"]
  DIRS["find_recipe_dirs: project recipes/, ebuild/recipes/, ~/.ebuild/index"] --> REG["PackageRegistry.scan"]
  REG --> RESV
  LOCK["ebuild.lock: Lockfile"] <--> RESV
  RESV --> GRAPH["DependencyGraph + run_graph"]
  GRAPH --> FETCH["PackageFetcher: .part download, SHA-256 check, extract"]
  FETCH --> BUILD["PackageBuilder: cmake, autoconf, make, meson, custom"]
  BUILD --> CACHE["PackageCache: _build/packages/name-version, .built marker"]
  CACHE --> PATHS["include and lib paths for NinjaBackend"]
  IDX["IndexSyncManager.sync"] --> DIRS
```

### Shipped recipes (`ebuild/recipes/`)

| Aspect | Detail |
| --- | --- |
| Path | `ebuild/recipes/*.yaml` (10 files) |
| Responsibility | Default package catalogue shipped inside the wheel (`[tool.setuptools.package-data]` in `pyproject.toml`) |
| Public interface | Recipe YAML keys `package`, `version`, `description`, `license`, `url`, `checksum` (`sha256:` form), `build`, `configure_args`, `dependencies` |
| Internal structure | cJSON 1.7.18, FreeRTOS 11.1.0, littlefs 2.9.3, LVGL 9.2.2, lwIP 2.2.0, Mbed TLS 3.6.0, nanopb 0.4.9.1, TinyUSB 0.18.0, Unity 2.6.1, zlib 1.3.1 |
| Dependencies | Upstream release archives at the recipe URLs |
| Tests | `tests/unit/test_shipped_recipes.py` |
| Design placement | Register F03 and K05 (licence field per recipe); EB:B06 asks for licence fields in registry records |

### Repository cache (`ebuild/deps/`)

| Aspect | Detail |
| --- | --- |
| Path | `ebuild/deps/__init__.py` (59 lines), `ebuild/deps/manager.py` (612 lines) |
| Responsibility | Keep eos, eBoot and eFirmware checkouts in `~/.ebuild/repos/` and resolve which checkout a command uses |
| Public interface | `DepsManager` (`setup`, `get_repo_path`, `is_available`, `update`, `status`, `link`, `unlink`, `set_url`, `set_branch`, `load_config`, `save_config`); constants `EBUILD_HOME`, `EBUILD_REPOS_DIR`, `EBUILD_CONFIG_PATH`, `DEFAULT_CONFIG`; environment variables `EBUILD_EOS_PATH`, `EBUILD_EBOOT_PATH`, `EBUILD_REPOS_DIR` |
| Internal structure | `get_repo_path` order: CLI override, environment variable, `repos.<name>.path` in `~/.ebuild/config.yaml`, cached clone, sibling directory, then the deprecated embedded `core/<name>` (with a `DeprecationWarning`); `DEFAULT_CONFIG` clones branch `master` of each repository |
| Dependencies | git (subprocess), pyyaml |
| Tests | `tests/unit/test_deps_manager.py`, `test_setup_stale_cache.py`, `tests/ebuild/test_deps_manager.py` |
| Design placement | EP2. EB:B01 asks for pinned revisions by default from one pin source; EB:B03 makes `setup`, `repos set-branch` and `integration` stack-lock consumers or deprecates them |

### Firmware builder and flashing (`ebuild/firmware/`)

| Aspect | Detail |
| --- | --- |
| Path | `ebuild/firmware/firmware.py` (137 lines), `ebuild/firmware/flash.py` (135 lines) |
| Responsibility | Build RTOS firmware with the RTOS's own tool; program and reset devices through vendor tools |
| Public interface | `FirmwareBuilder.build(source_dir, rtos, board, toolchain)` with `SUPPORTED_RTOS = ("zephyr", "freertos", "nuttx", "generic")`, `FirmwareError`; `flash(...)`, `reset(tool, target)`, `FLASH_TOOLS`, `FlashError`; CLI `firmware`, `flash` (extra runner arguments through `EBUILD_FLASH_RUNNER_ARGS`), `monitor` |
| Internal structure | Zephyr: `west build -b <board> <src> -d <out>`; FreeRTOS and generic: `cmake -B/-S` then `cmake --build`; NuttX: `make -C <src> BOARD=<board>`; flash tools: `openocd`, `pyocd flash`, `nrfjprog --program`, `esptool.py` (chip chosen by `_esptool_chip`), `st-flash` |
| Dependencies | west, CMake, Make, vendor flash tools, pyserial (for `monitor`, not declared) |
| Tests | `tests/unit/test_firmware_builder.py`, `test_flash.py`, `tests/unit/cli/test_flash_args.py`, `tests/unit/cli/test_serial_ports.py`, `test_monitor_command.py` |
| Design placement | EP4 for build. Architecture.md §3.2 names `firmware.py` the authoritative Zephyr adapter (EB:B05). `flash` is one of three programming paths; EI21 names the owner and EI10 adds target-ID readback, pinned digest and operator confirmation (EC09) |

### Linux system images (`ebuild/system/rootfs.py`, `kernel.py`, `image.py`)

| Aspect | Detail |
| --- | --- |
| Path | `ebuild/system/rootfs.py` (348 lines), `ebuild/system/kernel.py` (117), `ebuild/system/image.py` (328) |
| Responsibility | Assemble a root filesystem, build a kernel, pack disk images |
| Public interface | `RootfsBuilder` (`create_skeleton`, `install_init`, `configure_users`, `configure_network`, `install_packages`, `assemble`), `write_target_text`, `set_target_mode`, `RootfsError`; `KernelBuilder` (`configure`, `build`, `build_modules`, `get_image_path`), `KernelError`; `ImageBuilder.create(rootfs_dir, image_format, ...)` with `SUPPORTED_FORMATS = ("raw", "qcow2", "tar", "ext4", "squashfs")`, `ImageError` |
| Internal structure | `ebuild system` calls `RootfsBuilder.assemble(init_system="busybox", hostname="eos")` then `ImageBuilder.create`; its docstring names a kernel step, but `KernelBuilder` has no caller under `ebuild/cli/` (`rg KernelBuilder ebuild` matches only `ebuild/system/kernel.py`). `integration` and `pipeline` reuse `RootfsBuilder`; `qcow2` uses `qemu-img` |
| Dependencies | qemu-img, mkfs tools; standard library archive modules |
| Tests | `tests/unit/test_rootfs_accounts.py`, `test_rootfs_hostname.py`, `test_rootfs_line_endings.py`, `test_kernel_builder.py`, `test_system_image_ext4.py`, `test_system_image_tool_errors.py`, `test_image_private_file_modes.py` |
| Design placement | EP4 Linux workflow; Buildroot and Yocto fixtures come under EB:B15. EI21 records `system` as overlapping another owner |

### Environment doctor (`ebuild/system/doctor.py`)

| Aspect | Detail |
| --- | --- |
| Path | `ebuild/system/doctor.py` (182 lines) |
| Responsibility | Read-only host diagnosis |
| Public interface | `run_all()`, `host_checks()`, `toolchain_checks()`, `repo_checks()`, `format_report`, `exit_code`, `Check` (`name`, `status`, `detail`, `fix`); statuses `ok`, `missing`, `warn`; CLI `doctor [--json]` |
| Internal structure | Host checks: python, ninja, cmake, host compiler, size, git; cross toolchains `arm-none-eabi`, `aarch64-linux-gnu`, `xtensa-esp32-elf` with the boards each enables; eos and eBoot repository checks |
| Dependencies | Standard library |
| Tests | `tests/unit/test_doctor.py`, `test_doctor_host_compiler.py` |
| Design placement | EP0 and EP1; `doctor --target` is new under EB:B04; the host part of EC02 |

### Hardware analysis and generators (`ebuild/eos_ai/`, except the gate)

| Aspect | Detail |
| --- | --- |
| Path | `ebuild/eos_ai/eos_hw_analyzer.py` (759 lines), `eos_project_generator.py` (1,583), `kicad_parser.py` (504), `llm_integration.py` (394), `component_db.py` (326), `eagle_parser.py` (274), `eos_config_generator.py` (203), `eos_validator.py` (197), `eos_boot_integrator.py` (184), `prompts/templates.yaml` |
| Responsibility | Turn a text description, YAML board file, KiCad schematic, Eagle schematic or BOM CSV into a `HardwareProfile`, then generate eos and eBoot configuration and pruned project trees |
| Public interface | `EosHardwareAnalyzer` (`interpret_text`, `interpret_bom`, `interpret_kicad`, `interpret_eagle`, `interpret_file`, `analyze_with_llm`, `generate_prompt`), `HardwareProfile`; `KiCadParser.parse`, `EagleParser.parse`; `ComponentDB.lookup/search`; `EosConfigGenerator.generate_all` (`board.yaml`, `boot.yaml`, `build.yaml`, `eos_product_config.h`); `EosBootIntegrator.generate_from_boot_yaml`; `EosProjectGenerator.generate(profile, output, mode="copy" or "branch")`; `EosConfigValidator.validate_all/board/boot`; `LLMClient` (`auto`, `analyze`, `is_available`) with Ollama (`OLLAMA_HOST`, default `http://localhost:11434`) and OpenAI-compatible providers (`OPENAI_API_KEY` or `EOS_LLM_API_KEY`); CLI `analyze`, `pipeline`, `generate-board`, `generate-boot`, `generate-project` |
| Internal structure | Analyzer to generators is a deterministic rule engine; the LLM step is optional; `EosProjectGenerator` clones or copies eos and eBoot (through `DepsManager`) and prunes them to the modules the profile enables, in copy mode or as a git branch (`customer/generated` by default) |
| Dependencies | pyyaml; eos and eBoot checkouts; optional HTTP LLM endpoint |
| Tests | `tests/unit/test_component_db_search.py`, `test_config_generator_toolchain.py`, `test_eagle_parser_sheets.py`, `test_eos_project_board_prefix.py`, `test_eos_project_toolchain_prefix.py`, `test_eos_validator_null_sections.py`, `test_hw_analyzer_bom_csv.py`, `test_hw_analyzer_eagle_bom.py`, `test_kicad_parser_strings.py`, `test_kicad_peripheral_nets.py`, `test_llm_client.py`, `tests/ebuild/test_eos_ai.py`, `tests/ebuild/test_llm_integration.py` |
| Design placement | EP1 (draft input) and EP4 (protected generators). The writers are the EB:B02a seed inventory. ADR-206 decision 1 puts board facts and board HSI with ePhysicalAI-PCB-Hardware-Designs and makes eos, EoSim and eBoot descriptors derived from it with a board ID; the design does not place ebuild's own derivation of eos and eBoot descriptors (gap below) |

```mermaid
flowchart LR
  TXT["text"] --> ANA["EosHardwareAnalyzer"]
  YML["board YAML"] --> ANA
  KI["KiCad .kicad_sch"] --> KP["KiCadParser"] --> ANA
  EA["Eagle .sch"] --> EP["EagleParser"] --> ANA
  BOM["BOM CSV"] --> DB["ComponentDB"] --> ANA
  ANA -.->|"optional"| LLM["LLMClient: Ollama or OpenAI-compatible"]
  ANA --> PROF["HardwareProfile"]
  PROF --> CG["EosConfigGenerator: board.yaml, boot.yaml, build.yaml, eos_product_config.h"]
  CG --> BI["EosBootIntegrator: eboot_flash_layout.h and boot outputs"]
  CG --> VAL["EosConfigValidator"]
  PROF --> PG["EosProjectGenerator: pruned eos and eBoot copy or branch"]
  PROF --> SDKG["sdk_generator.generate_sdk_from_profile"]
  GATE["HardwareGenerationGate"] -.->|"not called by these writers today (EB:B02a)"| CG
```

### Hardware validation gate (`ebuild/eos_ai/hardware_gate.py`, `hardware_verifier.py`, `hardware_contract.py`)

| Aspect | Detail |
| --- | --- |
| Path | `ebuild/eos_ai/hardware_gate.py` (65 lines), `hardware_verifier.py` (1,491), `hardware_contract.py` (215) |
| Responsibility | Consumer side of EC03: authorize a protected generation request only for an exact, pinned, fully passing V0-V4 bundle |
| Public interface | `HardwareGenerationGate.authorize(request) -> VerificationResult`, `.authorize_and_generate(request, generate)`; `HardwareReceiptVerifier.verify(request)`; `ContractPin` (`repository`, `commit`, `contract_version`, `schema_uri`, `schema_sha256`, `schema_set_sha256`, `bundle_sha256`, `receipt_sha256`), `VerificationRequest` (`schema_path`, `bundle_path`, `product_id`, `pin`), `VerificationResult` (`authorized`, `denial_codes`), `DigestEvidence`, `GateEvidence`, `DenialEvidence`, `GenerationDenied`; enums `Verdict` and `ExecutionStatus`; constants `CONTRACT_VERSION = "1.0.0"`, `ECAD_REPOSITORY`, `REQUIRED_GATES = ("V0", "V1", "V2", "V3", "V4")`, nine `SCHEMA_FILES` |
| Internal structure | `ContractPin.__post_init__` rejects a non-canonical repository, a non-40-character commit, another contract version and malformed digests; the verifier recomputes digests from disk, validates documents against the pinned schema set with jsonschema (`Draft7Validator`), recomputes check, gate, execution and overall aggregates and appends a `DenialEvidence` with a stable code for each mismatch (codes in [ERROR-HANDLING.md](ERROR-HANDLING.md#hardware-authorization-denial-codes)) |
| Dependencies | jsonschema `>=4.18,<5`; the ePhysicalAI-PCB-Hardware-Designs v1 schema set |
| Tests | `tests/unit/test_hardware_validation_gate.py` |
| Design placement | EP2 and EP5; diagram 04 nodes "EB:B02a HardwareGenerationGate" and "EB:B02b"; end-to-end flow stage 3; authority row "Protected generation" (Z5) |

### Receipt validation command (`ebuild/validation/`)

| Aspect | Detail |
| --- | --- |
| Path | `ebuild/validation/receipts.py` (241 lines) |
| Responsibility | `ebuild receipts validate`: check a receipt and bundle against a consumer pin |
| Public interface | `validate_receipts(receipt, bundle_dir, pin) -> ReceiptVerdict`; `ReceiptPin` (`ecad_commit`, `contract_version`, `schema_digest`, `bundle_digest`); `ReceiptVerdict` (`authorized`, `reasons`, `product_id`) |
| Internal structure | Recomputes the bundle digest (`_bundle_digest`) and gate results; independent of `HardwareReceiptVerifier` (imports neither the contract module nor the verifier); the module docstring says generation does not call it yet |
| Dependencies | Standard library |
| Tests | `tests/unit/test_receipts.py` |
| Design placement | EP5. EI29 asks the contract index to name one authoritative receipt-verification implementation in ebuild ([ebuild#590](https://github.com/embeddedos-org/ebuild/issues/590)) |

### SDK generator and deliverables (`ebuild/sdk_generator.py`, `ebuild/deliverable_packager.py`)

| Aspect | Detail |
| --- | --- |
| Path | `ebuild/sdk_generator.py` (791 lines), `ebuild/deliverable_packager.py` (238 lines) |
| Responsibility | Produce a cross-compilation SDK for a target (toolchain file, sysroot layout, eBoot board config) and a deliverable ZIP of sources and build outputs |
| Public interface | `generate_sdk(target, output_dir, hardware_file)`, `generate_sdk_from_profile`, `list_targets`, `get_target_info`, `board_dir_for_mcu`, `board_dir_for_core`; tables `TARGET_ARCH` (14 targets), `EBOOT_BOARD` (14), `MCU_TO_EBOOT_BOARD` (136 MCU prefixes); `package_deliverable(target, version, build_dir, ...)`, `collect_source`, `SOURCE_REPOS` (eos, eboot, eai, eni, eipc, ebuild, eApps); CLI `sdk`, `package-deliverable` |
| Internal structure | `_resolve_eboot_board_dir` tries an exact `EBOOT_BOARD` match, then an MCU-prefix match, then a core-class match, and fails if none matches (`docs/architecture.md`, "Hardware AI") |
| Dependencies | eos and eBoot checkouts; cross toolchains |
| Tests | `tests/unit/test_sdk_from_profile.py`, `test_sdk_linker_stack_top.py`, `test_deliverable_eosuite_bin.py`, `test_deliverable_repo_count.py`, `test_deliverable_source_build_package.py` |
| Design placement | EP6; register S2-28 (eSDK: pinned SDK and toolchain). Both commands are in the EB:B02a seed inventory |

### Plugins (`ebuild/plugins/`)

| Aspect | Detail |
| --- | --- |
| Path | `ebuild/plugins/__init__.py` (119 lines), `ebuild/plugins/base.py` (130 lines) |
| Responsibility | Extension hooks for third-party packages |
| Public interface | `PluginBase` (`on_pre_build`, `on_post_build`, `on_package_resolve`, `on_hardware_analyze`, `register_commands`), `BuildContext`, `BuildResult`; `discover_plugins`, `get_plugins`, `notify_*`, `register_plugin_commands`; entry-point group `ebuild.plugins` (declared empty in `pyproject.toml`) |
| Internal structure | Discovery through `importlib.metadata.entry_points` (with a pre-3.10 mapping fallback); no module under `ebuild/cli/` calls discovery or the hooks |
| Dependencies | Standard library |
| Tests | `tests/unit/test_plugins.py` |
| Design placement | EP0 extension; EB:B05 decides whether the group is populated and loaded or documented as unused |

### Hashing (`ebuild/hashing.py`)

| Aspect | Detail |
| --- | --- |
| Path | `ebuild/hashing.py` (24 lines) |
| Responsibility | One streaming SHA-256 helper |
| Public interface | `sha256_file(path) -> str` |
| Internal structure | Reads in 1 MiB chunks |
| Dependencies | `hashlib` |
| Tests | `tests/unit/test_hashing.py` |
| Design placement | Cross-cutting; the digest primitive behind lock checksums, fetch verification and model registry entries |

### Project templates (`ebuild/templates/`)

| Aspect | Detail |
| --- | --- |
| Path | `ebuild/templates/{bare-metal,ble-sensor,linux-app,rtos-app,safety-critical,secure-boot}/` (30 files) |
| Responsibility | Scaffolding for `ebuild new` and `ebuild init` |
| Public interface | Each template has `README.md.template`, `build.yaml.template`, `eos.yaml.template`, `main.c.template`, `test_main.c.template`; `init` maps short names (`rtos`, `bare-metal`, `ble-sensor`, `linux`, `secure-boot`, `safety-critical`) through `INIT_TEMPLATES` in `ebuild/cli/golden_path.py` |
| Internal structure | `{{PLACEHOLDER}}` substitution (`docs/architecture.md`, "Templates") |
| Dependencies | Shipped as package data (`pyproject.toml`) |
| Tests | `tests/unit/test_new_scaffold.py`, `test_golden_path_commands.py` |
| Design placement | EP1; Journey B entry (ADR-204). Template descriptions that state a safety or security property are claims under EI16 |

### Header-only SDK (`sdk/`)

| Aspect | Detail |
| --- | --- |
| Path | `sdk/include/eos_sdk.h` (296 lines), `sdk/README.md`, `sdk/docs/compliance/`, `sdk/docs/qms/`, `sdk/LICENSE`, `sdk/NOTICE`, `sdk/SECURITY.md` |
| Responsibility | A single header that declares eos HAL, kernel, crypto, OTA, sensor, motor, filesystem, logging, debug, drivers, device tree, services, net, power and security APIs behind `EOS_SDK_*` switches |
| Public interface | `#include "eos_sdk.h"` with `EOS_SDK_ALL` or per-module defines; `EOS_SDK_VERSION_MAJOR 0`, `EOS_SDK_VERSION_MINOR 1` |
| Internal structure | Hand-written declarations; no generator in this repository produces it and nothing records which eos revision it matches |
| Dependencies | eos libraries at link time |
| Tests | None under `tests/` (`rg -l eos_sdk tests` returns nothing) |
| Design placement | None. The SDK the design asks ebuild for is the generated, pinned SDK of register S2-28 (`ebuild/sdk_generator.py`); generated bindings with golden vectors are register V1039 (eos-specs/ebuild). Gap below |

### Vendored eos (`core/eos`)

| Aspect | Detail |
| --- | --- |
| Path | `core/eos` (370 tracked files: `services`, `examples`, `products`, `boards`, `tests`, `docs`, `core`, `layers`, `backends`, `toolchains`, `systems`, `hal`, `drivers`, `kernel`, `debug` and others) |
| Responsibility | Copy of the eos repository used when no other eos checkout is found |
| Public interface | eos's own CMake project and headers; `core/eos/docs/architecture.md` is eos's document, not ebuild's |
| Internal structure | Pinned to `dc13c59d89f228c501c2399bcab76b5244426af5` with `baseline_drift: 41` (`core/UPSTREAM.yaml`) |
| Dependencies | Built by `CMakeLists.txt` only when no sibling or cached eos exists |
| Tests | `scripts/check_vendor_drift.py` in `vendor-drift.yml`; eos's own tests are not run by ebuild CI |
| Design placement | EB:B01 and eos ADR-019 (Proposed): replace with real pinned dependencies through the eos ADR-017 mechanism |

### Vendored eBoot (`core/eboot`)

| Aspect | Detail |
| --- | --- |
| Path | `core/eboot` (167 tracked files: `boards`, `include`, `core`, `docs`, `tests`, `toolchains`, `stage0`, `stage1`, `configs`, `tools`, `hal`) |
| Responsibility | Copy of the eBoot repository |
| Public interface | eBoot's own CMake project; `core/eboot/docs/architecture.md` belongs to eBoot |
| Internal structure | Pinned to `39b09253450b3789b66f64ff0465b03b7910295d` with `baseline_drift: 46` (`core/UPSTREAM.yaml`) |
| Dependencies | Built by `CMakeLists.txt` as for eos |
| Tests | Drift guard only |
| Design placement | As for eos; EC15 and EC16 stay with eBoot and eFirmware |

### Vendored layers (`layers/`)

| Aspect | Detail |
| --- | --- |
| Path | `layers/eai` (88 files, C), `layers/eni` (85 files, C), `layers/eipc` (74 files, Go with a C SDK in `sdk/c`), `layers/eosuite` (140 files, C and Python GUI) |
| Responsibility | Copies of eAI, eNI, eIPC and eApps (eosuite) trees, optional in the top-level CMake build and packed by `package-deliverable` |
| Public interface | Each tree's own build; `CMakeLists.txt` options `EOS_WITH_EAI`, `EOS_WITH_ENI`, `EOS_WITH_EIPC`, `EOS_WITH_EOSUITE`, `EOS_WITH_ALL` |
| Internal structure | No pin file and no drift guard (`core/UPSTREAM.yaml` lists only `core/eos` and `core/eboot`); `layers/eosuite/docs/ADR-001-deployment-architecture.md` is a vendored decision record (reconciled in [README.md](README.md#repository-local-adrs-and-design-documents)); `tests/unit/test_econverter_pdf_length.py` tests a file under `layers/eosuite/gui/apps/` |
| Dependencies | `ruff` excludes `layers/eosuite` and `mypy` excludes `layers/` (`pyproject.toml`, `ci.yml`) |
| Tests | One ebuild test reaches into `layers/eosuite`; the trees' own tests are not run by ebuild CI |
| Design placement | EB:B01: provenance pins and the same drift guard (architecture.md §2, "Vendored sources") |

### Top-level CMake build (`CMakeLists.txt`)

| Aspect | Detail |
| --- | --- |
| Path | `CMakeLists.txt` |
| Responsibility | Monorepo build of eos, eBoot and optional layers |
| Public interface | `project(EoS-Platform VERSION 0.1.0 LANGUAGES C)`; cache variables `EOS_TARGET`, `EOS_SOURCE_DIR`, `EBOOT_SOURCE_DIR`; options `EOS_BUILD_TESTS`, `EOS_WITH_*` |
| Internal structure | Source resolution order for eos: `../eos`, `$HOME/.ebuild/repos/eos`, `%USERPROFILE%/.ebuild/repos/eos`, then `core/eos` with a warning; eBoot likewise (also `../eBoot` and `../eboot`). The pinned vendored copy is therefore the last choice |
| Dependencies | CMake 3.16 or newer (`cmake_minimum_required`) |
| Tests | `release.yml` job `cross-compile` builds it for aarch64, arm and riscv64 |
| Design placement | EB:B01 (pinned by default, one pin source) |

```mermaid
flowchart TB
  CM["CMakeLists.txt EoS-Platform 0.1.0"] --> R1{"../eos exists?"}
  R1 -->|"yes"| SIB["sibling checkout: unpinned"]
  R1 -->|"no"| R2{"~/.ebuild/repos/eos exists?"}
  R2 -->|"yes"| CACHE["cached clone: branch master by default"]
  R2 -->|"no"| VEND["core/eos pinned dc13c59, with a warning"]
  CM --> OPT["EOS_WITH_EAI, ENI, EIPC, EOSUITE"]
  OPT --> LAY["layers/*: no pin"]
  UP["core/UPSTREAM.yaml"] --> DRIFT["scripts/check_vendor_drift.py"]
  DRIFT --> VEND
```

### Test suites (`tests/`)

| Aspect | Detail |
| --- | --- |
| Path | `tests/unit/` (84 entries including `tests/unit/cli/`), `tests/ebuild/` (16 test modules and `README.md`), `tests/functional/`, `tests/performance/`, `tests/simulation/`, `tests/support.py`, two C files `tests/test_emulation_simulation.c` and `tests/test_performance_benchmarks.c`, `tests_backup/test_qemu_targets.py`, `run_all_tests.py`, `pytest.ini` |
| Responsibility | ebuild's own verification |
| Public interface | `pytest` with `testpaths = tests`, `pythonpath = .`, `--strict-markers`; markers `eboot`, `eos`, `ebuild`, `integration`, `cross_repo`, `qemu`, `needs_yaml` (`pytest.ini`) |
| Internal structure | `ci.yml` job `test` runs `python -m pytest tests/` with coverage and `--cov-fail-under=0`; `nightly.yml` runs `-m "not qemu"` and, separately, `-m "qemu"`; `run_all_tests.py` runs five directories; `tests_backup/` is not under `testpaths` |
| Dependencies | pytest, pytest-cov, pytest-benchmark (installed in `ci.yml`) |
| Tests | Not applicable |
| Design placement | EP5 for ebuild itself; ADR-208 and EI28 for result semantics. This set makes no coverage claim |

### CI and release workflows (`.github/workflows/`)

| Aspect | Detail |
| --- | --- |
| Path | 15 files: `ci.yml`, `codeql.yml`, `scorecard.yml`, `release.yml`, `nightly.yml`, `weekly.yml`, `eosim-sanity.yml`, `simulation-test.yml`, `vendor-drift.yml`, `linked-issue.yml`, `auto-assign.yml`, `sync-release-branch.yml`, `deploy-pages.yml`, `book-build.yml`, `video-build.yml` |
| Responsibility | Build, test, gate, release and publish |
| Public interface | Required check name `CI Gate` (`ci.yml` job `ci-gate`); release on tags `v*.*.*` |
| Internal structure | Job-level detail in [EXECUTION-FLOW.md](EXECUTION-FLOW.md#build-test-and-release-flow-through-the-workflows) |
| Dependencies | Actions listed in [DEPENDENCY-GRAPH.md](DEPENDENCY-GRAPH.md#ci-actions) |
| Tests | `tests/unit/test_ci_gate.py`, `tests/unit/test_release_workflow.py` |
| Design placement | Catalog cluster Build/SDK/CI; register F01 and S2-21; EI06 and EB:B13 fold them into the allowlisted files ([ebuild#536](https://github.com/embeddedos-org/ebuild/issues/536)) |

### Helper scripts and tools (`scripts/`, `tools/`)

| Aspect | Detail |
| --- | --- |
| Path | `scripts/check_vendor_drift.py`, `tools/cad_pipeline.py`, `tools/golden-path-time.py` |
| Responsibility | Drift guard for `core/`; KiCad PCB annotations (`eos_mmap`, `eos_cpu`, `eos_peripheral`) to `eos_generated.ld`, `eos_generated.dts`, `eos_recipe.yaml` and `eos_toolchain.cmake`; per-leg golden-path timing that records a leg it cannot run as BLOCKED |
| Public interface | `check_vendor_drift.py [--list]` (exit 1 on new drift); `cad_pipeline.py <board.kicad_pcb> <output_dir>`; `golden-path-time.py [--ebuild-checkout PATH] [--log FILE]` (exit 2 on usage error) |
| Internal structure | Standalone scripts; `cad_pipeline.py` names eFab as its origin in its docstring |
| Dependencies | git (drift guard); standard library |
| Tests | `tests/unit/test_cad_pipeline.py` (uses `samples/eos_reference_board.kicad_pcb`) |
| Design placement | The drift guard serves EB:B01. `cad_pipeline.py` derives board HSI artifacts, which ADR-206 decision 1 assigns to the hardware repository; the efab relocation is OD-5; EB:B02a's inventory of protected entry points is the place to classify it ([ebuild#156](https://github.com/embeddedos-org/ebuild/issues/156)) |

### Examples (`examples/`)

| Aspect | Detail |
| --- | --- |
| Path | `examples/hello_world`, `multi_target`, `with_packages`, `rtos_firmware`, `linux_image`, `cortex_r5_safety`, `eradar360` |
| Responsibility | Sample `build.yaml` projects for docs and manual checks |
| Public interface | Each directory's `build.yaml` (and `eos.yaml` in `eradar360`) |
| Internal structure | `examples/hello_world/_build/` and `examples/multi_target/_build/` (with `.ninja_log`, `build.ninja`, `compile_commands.json` and a built executable) are committed |
| Dependencies | A host C compiler; `with_packages` needs the zlib recipe |
| Tests | Only `tests/unit/test_integration_commands_registered.py` mentions an example (`examples/eradar360/eos.yaml`); `eosim-sanity.yml` scaffolds a fresh project instead |
| Design placement | Host baseline fixtures (ES01) once EB:B04 and EB:B05 add native parity fixtures |

### Hardware intake samples (`hardware/`, `samples/`)

| Aspect | Detail |
| --- | --- |
| Path | `hardware/README.md`, `hardware/board/*.yaml` (six board descriptions), `hardware/board/sample_stm32f4_sensor.kicad_sch`, empty `hardware/{boot,soc,software,storage}/.gitkeep`, `samples/eos_reference_board.kicad_pcb` |
| Responsibility | Inputs for `ebuild analyze` and `tools/cad_pipeline.py` |
| Public interface | Board YAML keys such as `board_name`, `revision`, `mcu`, `peripherals` (for example `hardware/board/eradar360.yaml`) |
| Internal structure | Intake layout described in `hardware/README.md`; outputs go to `_generated/` |
| Dependencies | None |
| Tests | `tests/unit/test_cad_pipeline.py` |
| Design placement | Not placed: board facts belong to ePhysicalAI-PCB-Hardware-Designs (ADR-206), and these descriptors carry no board ID or pinned hardware commit (gap below) |

### Documentation (`docs/`)

| Aspect | Detail |
| --- | --- |
| Path | `docs/*.md` (legacy `architecture.md`, `golden-path.md`, `dependency-management.md`, `compatibility.md`, `quantize.md`, `quantize-mcu-target.md`, `quantize-fail-closed.md`, `ai-input-formats.md`, `eos_ai_guide.md`, `cli-test.md`, `rust_cargo_guide.md`, `task_cortex_r5_example.md`), `docs/guides/`, `docs/wiki/`, `docs/book/`, `docs/compliance/`, `docs/certification/`, `docs/qms/`, `docs/site/`, `docs/manifest.json`, `mkdocs.yml`, this set |
| Responsibility | User and contributor documentation |
| Public interface | MkDocs site (`mkdocs.yml`), GitHub Pages product page (`deploy-pages.yml`), book PDF (`book-build.yml`, pandoc 3.6.1) |
| Internal structure | Every design-relevant document is reconciled in [README.md](README.md#repository-local-adrs-and-design-documents) |
| Dependencies | MkDocs; pandoc and the Eisvogel template for the book |
| Tests | None for content |
| Design placement | EI17 (architecture set), EI16 (claims) |

### Agent and process documents

| Aspect | Detail |
| --- | --- |
| Path | `.ai/*.md` (ten role prompts), `AGENTS.md`, `CLAUDE.md`, `ORCHESTRATION.md`, `MODES.md`, `MEMORY.md`, `HANDOFF.md`, `TASKS.md`, `VERIFY.md`, `QUALITY.md`, `TESTING.md`, `llms.txt`, `llms-full.txt` |
| Responsibility | Working rules for coding agents and contributors |
| Public interface | Markdown only; `ORCHESTRATION.md` and `MODES.md` carry the marker `generated: eos-ai-scaffold` |
| Internal structure | Planner, architect, implementer, reviewer and documentation roles; verification states `PASS`, `FAIL`, `NOT RUN`, `UNKNOWN` (`MODES.md`) |
| Dependencies | None |
| Tests | None |
| Design placement | Process, not product design. Register V1034 (engineering agents and release authority) applies to how agents may act; `llms-full.txt` repeats statements from `docs/architecture.md` that this set corrects |

### Packaging and distribution

| Aspect | Detail |
| --- | --- |
| Path | `pyproject.toml`, `install.sh`, `install.bat`, `Dockerfile`, `sbom.json`, `CITATION.cff`, `CHANGELOG.md`, `.reuse/dep5`, `NOTICE`, `LICENSE` |
| Responsibility | Distribution metadata and installers for ebuild itself |
| Public interface | Distribution `embeddedos-ebuild` 3.0.1; package data `templates/*/*.template`, `recipes/*.yaml`; `Dockerfile` stages `test-runner` and `production` |
| Internal structure | Version sources disagree (table in [DEPENDENCY-GRAPH.md](DEPENDENCY-GRAPH.md#version-metadata-today)) |
| Dependencies | setuptools `>=68.0`, wheel |
| Tests | `tests/unit/test_windows_installer.py`, `test_sources_are_importable.py`, `tests/ebuild/test_smoke_imports.py` |
| Design placement | EP6 for ebuild's own independent tool release (ADR-204 scope 1, EI06) |

### Promotional media

| Aspect | Detail |
| --- | --- |
| Path | `promo/promo_scene.py`, `promo/generate_audio.py`, `docs/videos/ebuild_marketing.mp4` (about 21 MB), `docs/site/` |
| Responsibility | Marketing video and product page |
| Public interface | `video-build.yml` (`manim render ... ProductPromo`), `deploy-pages.yml` |
| Internal structure | Scene and narration scripts; `ruff` ignores star imports used by the scene (`pyproject.toml` comment) |
| Dependencies | `manim==0.18.1`, `edge-tts`, `mutagen` installed by `video-build.yml` |
| Tests | None |
| Design placement | Not an engineering-plane responsibility; EI18 (committed large media) and EI06 (workflow allowlist) apply |

### Repository policy and contributor files

| Aspect | Detail |
| --- | --- |
| Path | `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `SECURITY-STANDARDS.md`, `CODEOWNERS`, `.github/PULL_REQUEST_TEMPLATE.md`, `.gitmessage`, `codecov.yml`, `.coveragerc`, `.yamllint.yml`, `.gitattributes`, `.gitignore`, `demo.md` |
| Responsibility | Contribution rules, review ownership, disclosure policy, commit and pull-request templates, coverage and lint configuration, and a short build walkthrough |
| Public interface | `CONTRIBUTING.md` asks for a DCO `Signed-off-by` line and SPDX headers on new files; `CODEOWNERS` has one `*` rule; the pull-request template has Summary, Type of Change, Changes, Testing, Pre-Submission Checklist and Related Issue sections; `.gitmessage` gives a `<type>(<scope>): <subject>` commit template; `demo.md` is a walkthrough that builds a small C program with `ebuild build` |
| Internal structure | `codecov.yml` sets project and patch status targets of 100% with a 1% threshold, while `ci.yml` passes `--cov-fail-under=0` to pytest; `.coveragerc` measures branches and omits tests; `.yamllint.yml` extends `default`, ignores `.venv/` and `core/` and disables line length |
| Dependencies | Codecov upload in `ci.yml`; yamllint in `ci.yml` job `test` |
| Tests | None for these files; DCO and SPDX enforcement is not verified (no workflow checks them) |
| Design placement | Owners and the release reviewer are OD-7 and EI12; claims in `SECURITY.md` and `SECURITY-STANDARDS.md` fall under EI16; this set makes no coverage claim |

## Extension points

- **Plugins.** `pyproject.toml` declares the entry-point group `[project.entry-points."ebuild.plugins"]` with no entries. `ebuild/plugins/__init__.py` defines `discover_plugins`, `notify_pre_build`, `notify_post_build`, `notify_package_resolve`, `notify_hardware_analyze` and `register_plugin_commands`; at d30ae52 no module under `ebuild/cli/` calls them (search: `rg discover_plugins ebuild/cli` returns nothing), and `tests/unit/test_plugins.py` exercises them directly. `llms-full.txt` line 146 and `docs/architecture.md` ("CLI") state that the CLI loads plugins at startup; the code does not.
- **Recipes.** Project-local `recipes/` take precedence over shipped `ebuild/recipes/`, then the cached remote index (`README.md`, "Features"; `ebuild/packages/registry.py`).
- **Templates and boards.** New templates go under `ebuild/templates/`; the board guide is [`docs/guides/adding_a_board.md`](../guides/adding_a_board.md); eBoot board mappings are edited in `EBOOT_BOARD` and `MCU_TO_EBOOT_BOARD` (`ebuild/sdk_generator.py`).
- **Build backends.** Adding a backend means editing `ebuild/build/dispatch.py`; there is no adapter interface yet.
- **Repository locations.** `EBUILD_EOS_PATH`, `EBUILD_EBOOT_PATH`, `repos link` and `repos set-url` redirect where eos and eBoot come from (`ebuild/deps/manager.py`).

## Current state

- The code base maps onto the planes as shown above, but the planes are not separate modules; most orchestration lives in `ebuild/cli/commands.py` (3,656 lines).
- `HardwareGenerationGate` and `HardwareReceiptVerifier` exist and are tested (`tests/unit/test_hardware_validation_gate.py`); `ebuild/validation/receipts.py` states its own scope as "the verifier and its CLI exist and are tested, but generation does NOT call them yet".
- `ebuild/core/graph.py` and `ebuild/core/scheduler.py` order and run targets and packages inside one build; they are not the cross-component task DAG of EC05.
- `ebuild/packages/cache.py` tracks built packages with a `.built` marker per package directory; it is not a content-addressed cache (architecture.md §3).
- `detect_backend` in `ebuild/build/dispatch.py` returns the first match in a fixed order (CMake, Meson, Cargo, Kbuild, Make, then Ninja).
- Two library modules have no CLI caller: `ebuild/system/kernel.py` (`KernelBuilder`) and `ebuild/packages/profiles.py` (`BuildProfile`); both have unit tests.
- Four subsystems have no place in the organisation design: `sdk/`, `hardware/` with `samples/`, the promotional media and the agent process documents (the last two need none).

## Target state (v10.2.1)

- **Adapter boundary (EB:B05).** A new `BackendAdapter` interface with read-only `probe`, `capabilities`, `inspect`, `plan`, `collect` and `diagnose`. Inspection never executes project scripts; planned tasks declare argv, cwd, inputs, outputs, tools, environment, limits, timeout, authorization class and expected result. Unknown required capabilities fail; optional ones report "unsupported". The `ebuild.plugins` group is either populated and loaded or documented as unused. `ebuild/firmware/firmware.py` is named the authoritative Zephyr adapter; the eos C `zephyr_backend` is a separate path.
- **Read-only import (EB:B04).** New commands `detect`, `import --dry-run/--apply`, `plan --json`, `artifacts list`, `release --dry-run` and the option `doctor --target`, each shipped only after compatibility tests. `--backend auto` reports ambiguity instead of taking the first match.
- **Cross-component DAG and cache (EB:B07, EC05).** Component-level tasks with cycle, duplicate-output, cancellation and timeout handling; an action key binding tool, lock, source and environment digests; staging and atomic promotion; protected outputs re-authorized before cache materialization.
- **Protected generation (EB:B02a, EB:B02b, ADR-205).** Every protected entry point inventoried in EB:B02a calls the gate before any callback or cache restore, and rights and scope admission (EI03) is checked after the gate passes.
- **Boundaries (EI21).** `integration`/`repos` move toward embeddedos-stack, `model`/`quantize` toward eAI; one owner is named for device programming among eBoot `eflash.py`, `ebuild flash` and `eosim hil flash`.
- **Vendored sources (EB:B01, eos ADR-019).** `core/` and `layers/` are replaced by pinned dependencies; until then `layers/*` come under provenance pins and the drift guard.
- **EP0 contract.** One plan, result and diagnostic contract shared by the CLI, EoStudio and CI, with a conformance fixture for EoStudio `ebuild_backend.py` (architecture.md §3, EC13).

## Gaps

| Gap | Evidence | Tracked by |
| --- | --- | --- |
| No `BackendAdapter` interface; backends are hard-coded in the dispatcher | `ebuild/build/dispatch.py` (`TIER_1`, `TIER_2`, `TIER_3`, `BackendDispatcher`) | EB:B05 ([ebuild#560](https://github.com/embeddedos-org/ebuild/issues/560)) |
| `ebuild.plugins` group declared but empty and plugin discovery not called by the CLI; `llms-full.txt` and `docs/architecture.md` say plugins load at startup | `pyproject.toml`; `ebuild/plugins/__init__.py`; `llms-full.txt` line 146 | EB:B05 |
| `HardwareGenerationGate` has no caller in the `ebuild` package outside its own module | `rg HardwareGenerationGate ebuild` matches only `ebuild/eos_ai/hardware_gate.py`; `ebuild/validation/receipts.py` module docstring | EB:B02a ([ebuild#156](https://github.com/embeddedos-org/ebuild/issues/156)) |
| Two independent EC03 consumer implementations: `HardwareReceiptVerifier` (gate) and `validate_receipts` (`receipts validate`) | `ebuild/eos_ai/hardware_verifier.py`; `ebuild/validation/receipts.py` | [ebuild#590](https://github.com/embeddedos-org/ebuild/issues/590), EI29 ([embeddedos-stack#71](https://github.com/embeddedos-org/embeddedos-stack/issues/71)) |
| `--backend auto` takes the first match instead of reporting ambiguity | `ebuild/build/dispatch.py` `detect_backend` | EB:B04 ([ebuild#559](https://github.com/embeddedos-org/ebuild/issues/559)) |
| New Journey A commands (`detect`, `import`, `plan --json`, `artifacts list`, `release --dry-run`, `doctor --target`) do not exist | `ebuild --help` at d30ae52 | EB:B04 |
| No cross-component task DAG or content-addressed cache | `ebuild/core/scheduler.py`; `ebuild/packages/cache.py` | EB:B07 ([ebuild#562](https://github.com/embeddedos-org/ebuild/issues/562)) |
| No conformance fixture for the EoStudio CLI consumer | No test under `tests/` runs EoStudio `ebuild_backend.py`; the only mention is a docstring in `tests/unit/test_documented_commands_exist.py` | EI07 ([EoStudio#149](https://github.com/embeddedos-org/EoStudio/issues/149)) |
| `ebuild system` documents a kernel step that it does not run; `KernelBuilder` has no CLI caller | `ebuild/cli/commands.py` (`system` docstring and body); `rg KernelBuilder ebuild` | EB:B15 ([ebuild#565](https://github.com/embeddedos-org/ebuild/issues/565)) |
| `sdk/include/eos_sdk.h` is a hand-written eos API header with no generator, no recorded eos revision and no test; the design neither places it nor allocates register V1039 (generated bindings, owner eos-specs/ebuild) to a backlog item | `sdk/include/eos_sdk.h` (`EOS_SDK_VERSION_MAJOR 0`); `rg -l eos_sdk tests` returns nothing; capability register V1039; no V1039 reference in the ecosystem backlog | tracked in [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) (see [README.md](README.md#gaps)) |
| ebuild derives eos and eBoot board descriptors and HSI artifacts (`board.yaml`, `boot.yaml`, `eboot_flash_layout.h`, linker script, DTS) and keeps sample board descriptors, but ADR-206 and EI34 name only eos, EoSim and eBoot as derived-descriptor holders and EC04 does not list ebuild | `ebuild/eos_ai/eos_config_generator.py`, `ebuild/eos_ai/eos_boot_integrator.py`, `tools/cad_pipeline.py`, `hardware/board/`; ADR-206 decision 1; EI34; contract index EC04 row | tracked in [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) (see [README.md](README.md#gaps)) |
| Built outputs are committed under `examples/hello_world/_build/` and `examples/multi_target/_build/` | `git ls-files examples` lists `_build/build.ninja`, `_build/compile_commands.json`, `_build/hello`, `_build/myapp` and `.ninja_log` files | tracked in [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) (see [README.md](README.md#gaps)) |
| Vendored layers are edited and tested in place without a pin | `tests/unit/test_econverter_pdf_length.py` targets `layers/eosuite/gui/apps/econverter.py`; `core/UPSTREAM.yaml` | EB:B01 ([ebuild#556](https://github.com/embeddedos-org/ebuild/issues/556)) |
