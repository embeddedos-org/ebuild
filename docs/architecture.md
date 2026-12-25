# Architecture Overview

> **Naming context:** The tool is called `ebuild` (short for "EoS Build Tool"). It is **not** related to [Gentoo's ebuild format](https://wiki.gentoo.org/wiki/Ebuild). When referring to this tool in documentation, prefer "EoS ebuild" or "EmbeddedOS Build Tool" to avoid confusion.

## System Diagram

```mermaid
graph TD
    subgraph CLI["ebuild CLI (Python)"]
        CMD["cli/commands.py<br/>CLI Commands"]
    end

    subgraph BUILD["Build Orchestrator"]
        ORCH["build/dispatch.py<br/>Backend Dispatcher"]
        NINJA["build/ninja_backend.py<br/>Ninja Backend"]
        TC["build/toolchain.py<br/>5 Predefined Toolchains"]
    end

    subgraph PACKAGES["Package Pipeline"]
        SYNC["packages/index_sync.py<br/>Remote Index Sync"]
        REPO["packages/repository.py<br/>Package Discovery"]
        RECIPE["packages/recipe.py<br/>Recipe Schema"]
        REG["packages/registry.py<br/>Package Registry"]
        RESOLVE["packages/resolver.py<br/>Dependency Resolver"]
        FETCH["packages/fetcher.py<br/>Package Fetcher"]
        BUILDER["packages/builder.py<br/>Package Builder"]
        CACHE["packages/cache.py<br/>Build Cache"]
        LOCK["packages/lockfile.py<br/>Lockfile"]
        PROFILES["packages/profiles.py<br/>Build Profiles"]
    end

    subgraph HWAI["Hardware AI"]
        ANALYZER["eos_ai/eos_hw_analyzer.py<br/>MCU & Peripheral Analysis"]
        PROJGEN["eos_ai/eos_project_generator.py<br/>Project & Config Generator"]
    end

    subgraph CORE["Core Components (Native)"]
        EOS["core/eos/<br/>HAL, Kernel, Crypto, Drivers"]
        EBOOT["core/eboot/<br/>Bootloader, 26 Board Ports"]
    end

    subgraph LAYERS["Optional Platform Layers"]
        EAI["layers/eai/<br/>AI & Embedded Inference"]
        ENI["layers/eni/<br/>Neural Interface"]
        EIPC["layers/eipc/<br/>Secure IPC SDK"]
        EOSUITE["layers/eosuite/<br/>Developer Tools"]
    end

    subgraph HW["Hardware Intake"]
        BOARD["hardware/board/<br/>KiCad, Eagle, YAML, BOM"]
        SOC["hardware/soc/<br/>Datasheets, TRMs"]
        BOOT["hardware/boot/<br/>Image Layout, Boot Flow"]
        SW["hardware/software/<br/>Device Trees, Linker Scripts"]
    end

    subgraph SDK_OUT["SDK Output"]
        SDKGEN["sdk_generator.py"]
        SDKAPI["sdk/include/<br/>Header-only API"]
    end

    subgraph TEMPLATES["Project Templates"]
        T1["bare-metal"]
        T2["rtos-app"]
        T3["linux-app"]
        T4["safety-critical"]
        T5["secure-boot"]
        T6["ble-sensor"]
    end

    CMD --> ORCH
    CMD --> SDKGEN
    CMD --> ANALYZER
    CMD --> PROJGEN
    CMD --> SYNC
    CMD --> REPO

    SYNC --> REPO
    REPO --> REG

    ORCH --> NINJA
    ORCH --> TC
    ORCH --> EOS
    ORCH --> EBOOT
    ORCH --> EAI
    ORCH --> EIPC

    ORCH --> RECIPE
    RECIPE --> REG
    REG --> RESOLVE
    RESOLVE --> FETCH
    FETCH --> BUILDER
    BUILDER --> CACHE
    RESOLVE --> LOCK

    BOARD --> ANALYZER
    SOC --> ANALYZER
    BOOT --> ANALYZER
    SW --> ANALYZER

    ANALYZER --> PROJGEN
    PROJGEN --> T1
    PROJGEN --> T2
    PROJGEN --> T3
    PROJGEN --> EOS
    PROJGEN --> EBOOT

    TC -->|cmake| EOS
    TC -->|cmake| EAI
    TC -->|cmake| EIPC

    SDKGEN --> SDKAPI
```

## Subsystem Details

### CLI (`ebuild/cli/`)

The entry point for all user interaction. 18 commands implemented in `commands.py` using [Click](https://click.palletsprojects.com/). Key commands:

- `ebuild build` — orchestrate a full build from `build.yaml`
- `ebuild new` — scaffold a project from a template
- `ebuild analyze` — run the hardware analyzer on schematics
- `ebuild sdk` — generate a cross-compilation SDK
- `ebuild package` — create a versioned deliverable ZIP

At startup, the CLI loads any installed [plugins](guides/customization.md) via Python entry points (`ebuild.plugins`).

### Build Orchestrator (`ebuild/build/`)

Dispatches builds to the appropriate backend based on the project's build system:

| Backend | Used For |
|---------|----------|
| CMake | Core EoS, eBoot, EAI, ENI |
| Make | EIPC (Go components) |
| Meson | Optional modules |
| Cargo | Rust components |
| Kbuild | Linux kernel builds |
| Ninja | Custom ebuild backend |

#### Incremental correctness in the Ninja backend

The generated `cc` rule compiles with `-MMD -MF $out.d` and declares
`depfile = $out.d` / `deps = gcc`. The compiler writes out the list of headers
each object actually pulled in, and Ninja folds that list into its dependency
graph.

This matters because `build.yaml` only lists *sources*. Without a depfile Ninja
has no way to learn that `main.o` includes `mathlib.h`, so editing a header
would leave the stale object in place and the build would report success. The
depfile is what makes `ebuild build` safe to run incrementally.

The flags assume a GCC-compatible driver (`gcc`, `clang`, `arm-none-eabi-gcc`),
which is the same assumption the rest of the generated rules already make with
`-I`, `-D`, `-c` and `-o`.

The **toolchain manager** (`toolchain.py`) maintains 5 predefined cross-compilation toolchains:

- `host` — native x86_64
- `arm-none-eabi` — ARM bare-metal (Cortex-M/R)
- `aarch64-linux-gnu` — ARM64 Linux
- `riscv64-linux-gnu` — RISC-V 64
- `xtensa-esp32-elf` — ESP32

### Package Pipeline (`ebuild/packages/`)

A full dependency management system:

```
recipe.yaml → Registry → Resolver → Fetcher → Builder → Cache
                                        ↓
                                    Lockfile
```

1. **Recipe** (`recipe.py`) — YAML schema defining package name, version, URL, checksum, build system, dependencies
2. **Registry** (`registry.py`) — scans recipe directories (local, system, and cached remote) and indexes available packages
3. **Index Sync** (`index_sync.py`) — downloads, validates, and manages remote package repository indices and recipe caches (`~/.ebuild/index/`) with offline fallback
4. **Repository** (`repository.py`) — unified package discovery and multi-source search engine (`ebuild search`)
5. **Resolver** (`resolver.py`) — dependency resolution with version constraint solving
6. **Fetcher** (`fetcher.py`) — downloads and verifies source archives against SHA-256 integrity pins
7. **Builder** (`builder.py`) — builds packages using the specified build system (CMake, Make, Meson, autoconf)
8. **Cache** (`cache.py`) — caches built artifacts to avoid rebuilding
9. **Lockfile** (`lockfile.py`) — records exact resolved versions for reproducibility
10. **Profiles** (`profiles.py`) — composable build profiles (minimal, standard, full, custom)

### Hardware AI (`ebuild/eos_ai/`)

The hardware analyzer parses schematic inputs (KiCad, Eagle, YAML, BOM CSV, plain text) and produces a `HardwareProfile`:

- MCU detection via `MCU_DATABASE` (15+ MCU families)
- 24+ peripheral types detected
- Flash/RAM size and clock frequency extraction
- Generates: `board.yaml`, `boot.yaml`, `build.yaml`, `eos_product_config.h`, `eboot_flash_layout.h`, linker scripts

The **project generator** maps hardware profiles to eboot board ports, eos toolchains, and platform configurations.

The eboot board port comes from a three-stage lookup in
`_resolve_eboot_board_dir()` (`ebuild/sdk_generator.py`), tried in order:

1. exact target name in the `EBOOT_BOARD` table;
2. MCU-prefix match in `MCU_TO_EBOOT_BOARD`, so a detected `nrf52840`
   resolves to `nrf52`;
3. core-class match against the generic boards eBoot ships, so `stm32f103`
   resolves to `cortex_m3`.

No stage matching is a hard error; the caller fails closed rather than
inventing a board. Change a mapping in `EBOOT_BOARD` or
`MCU_TO_EBOOT_BOARD`, not in the resolver, which only reads them.

Whichever stage answers, the board must match the part's **core**: RP2040 is
a Cortex-M0+, so its `EBOOT_BOARD` row is `cortex_m0plus`, not a Cortex-M4F
board such as `samd51`. `test_rp2040_eboot_board_matches_its_core` pins that
case.

### Layer System

Layers are optional components of the top-level CMake build
(`CMakeLists.txt`). Each is off by default and is turned on with its CMake
option, or all at once with `-DEOS_WITH_ALL=ON`; the `ebuild` CLI has no
`--with` option:

| Layer | Directory | CMake Option | Build System | Notes |
|-------|-----------|--------------|--------------|-------|
| EAI | `layers/eai/` | `EOS_WITH_EAI` | CMake | 12 LLM models, agent loop, Ebot server |
| ENI | `layers/eni/` | `EOS_WITH_ENI` | CMake | Neuralink adapter, BCI framework |
| EIPC | `layers/eipc/` | `EOS_WITH_EIPC` | Make (Go) + CMake (C SDK) | Go server + C client SDK; the option adds only `layers/eipc/sdk/c` |
| eOSuite | `layers/eosuite/` | `EOS_WITH_EOSUITE` | CMake | Excluded on Windows |

### Templates

6 project templates in `ebuild/templates/` use `{{PLACEHOLDER}}` variable substitution:

- `bare-metal` — minimal embedded application
- `rtos-app` — FreeRTOS/EoS RTOS application
- `linux-app` — Linux user-space application
- `safety-critical` — IEC 61508/ISO 26262 compliant (Cortex-R targets)
- `secure-boot` — secure boot chain with crypto verification
- `ble-sensor` — BLE sensor device (Nordic nRF52)
