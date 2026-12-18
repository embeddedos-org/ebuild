# Feature Status

ebuild is in active development at version 3.0.1, and maturity differs sharply by area. This page separates what is tested, what is only dispatched, and what is a contract waiting for an implementation.

## Legend

| Mark | Meaning |
|---|---|
| **Solid** | Implemented and covered by the test suite |
| **Partial** | Implemented, but not verified end to end against the real tool or target |
| **Stand-in** | Works, with a substitute for the intended component |
| **Contract** | Interface fixed; no implementation behind it |
| **Absent** | Mentioned somewhere; no code |

## By area

| Area | State | Evidence and limits |
|---|---|---|
| `build.yaml` parsing and validation | **Solid** | Unit tests; clear errors for malformed input |
| Target dependency graph and build order | **Solid** | Unit tests |
| Ninja generation, `compile_commands.json`, depfiles | **Solid** | End-to-end tests compile real C |
| Dispatch to CMake, Make, Meson, Cargo, Kbuild | **Solid** | Unit tests |
| Toolchain resolution | **Solid** | Fails closed on an unknown or missing cross compiler |
| `ebuild test` | **Solid** | Fails when ctest, meson or cargo ran no tests; reports only counts the runner printed |
| `ebuild doctor` | **Solid** | Text and JSON output |
| Packages: `add`, `install`, `search`, `update-index` | **Solid** | 10 shipped recipes; SHA-256 pins |
| Scaffolding: `init`, `new` | **Solid** | 6 templates |
| Hardware analysis and config generation | **Solid** as a rule engine | Output is a draft to review; CLI generators are not routed through the eCAD gate |
| eCAD validation gate | **Solid** as a library API | `HardwareGenerationGate`; `ebuild receipts validate` on the CLI |
| RTOS firmware (`firmware`) | **Partial** | Zephyr via `west build`; all RTOS paths tested with a stubbed subprocess |
| Linux system images (`system`) | **Partial** | Unit-tested rootfs, kernel and image code; no end-to-end image verified |
| Simulation (`sim`) | **Stand-in** | Arm Cortex-M boards run on QEMU `lm3s6965evb`, not on EoSim and not on a model of the board |
| EoSim bridge (`platforms`) | **Partial** | Reads EoSim's registry; cannot run an ebuild project on EoSim |
| Golden path, scaffold to first run | **Partial** | Install, scaffold and host build measured; simulation leg unmeasured |
| Model quantization (`quantize`) | **Contract** | Validates, prints a plan, writes nothing, exits 2 |
| Model registry (`model …`) | **Solid** | `.ebuild/models.json` with content hashes |
| Buildroot | **Absent** | Named in the package description only |
| Overlays | **Absent** from the CLI | A guide exists; no `overlay` command is registered in 3.0.1 |

## Test evidence

Run for this wiki on Ubuntu 24.04, Python 3.13, GCC 13.3.0, at commit `e224ecf`:

```
1420 passed, 5 skipped, 3 xfailed in 11.22s
```

| Check | Result |
|---|---|
| `pytest` | 1420 passed, 5 skipped, 3 xfailed |
| `examples/hello_world`: build and run | OK |
| `examples/multi_target`: build | OK |
| A library + executable + test project: build, run, `ebuild test` | OK |
| `ebuild analyze` from text; `generate-board` from the sample KiCad schematic | OK, with validator warnings |
| `ebuild init` | OK |
| `ebuild install` | **NOT RUN** to completion: archive downloads were blocked in this environment |
| `ebuild sim`, `firmware`, `flash`, `system`, `package` | **NOT RUN**: no Arm toolchain, QEMU, EoS checkout, hardware or `efwtool` |
| Tests marked `qemu` | Skipped: QEMU not installed |

## Known rough edges

- `examples/with_packages` pins zlib `1.2.13`; the shipped recipe is `1.3.1`, so `ebuild install` fails there until the pin is changed.
- The `rtos` template is a producer/consumer demo that prints. It does not blink an LED, whatever the project is named.
- The Python floor is 3.8 in `pyproject.toml`, while [`docs/compatibility.md`](https://github.com/embeddedos-org/ebuild/blob/master/docs/compatibility.md) lists 3.9 as the minimum, and CI tests 3.11 to 3.13. EoSim asks for 3.9 or newer.
- `SECURITY.md` lists `0.1.x` as the supported version; the package is at 3.0.1.
- `docs/dependency-management.md` shows an older default repository URL in its examples.
- There is no coverage threshold in CI yet (`--cov-fail-under=0`); reviewers enforce test coverage.

## Claims the project does not make

- That a board in `sdk --list` or `doctor` has been run on hardware.
- That a simulated run reflects a board's peripherals or timing.
- Any time-to-first-run figure for the full chain.
- That generated hardware configuration is verified, or contract-gated.
- That quantization produces an artifact.

## Versions

| | |
|---|---|
| Package | `embeddedos-ebuild` 3.0.1 |
| Changelog | [`CHANGELOG.md`](https://github.com/embeddedos-org/ebuild/blob/master/CHANGELOG.md) |
| Vendored eos | pinned at `dc13c59` |
| Vendored eBoot | pinned at `39b0925` |
