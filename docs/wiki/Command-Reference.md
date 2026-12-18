# Command Reference

Every command in ebuild 3.0.1, grouped by job. Run `ebuild <command> --help` for the authoritative option list; `-v` before the command turns on verbose output.

```bash
ebuild --version
ebuild -v build
```

## Build

| Command | What it does |
|---|---|
| `info` | Show the project, targets, packages and build order parsed from `build.yaml` |
| `configure` | Generate build files without building. `--board` records a board for later commands |
| `build` | Parse, detect the backend, build. Ends with a size report |
| `test` | Build and run the project's tests |
| `clean` | Remove the build output directory |
| `doctor` | Diagnose the host environment; `--json` for scripts |

Common options for `configure`, `build` and `test`:

| Option | Meaning |
|---|---|
| `--config PATH` | Build file to use |
| `--build-dir PATH` | Output directory |
| `--backend` | `auto`, `cmake`, `make`, `meson`, `cargo`, `ninja`, `kbuild` |
| `--board TEXT` | Target board, for example `stm32f4` or `nrf52`. On `build` it triggers the full pipeline first |
| `--hardware PATH` | Hardware design file, used with `--board` (`build`) |
| `-j, --jobs N` | Packages built concurrently (`build`); default 1 |
| `--filter TEXT` | Only tests whose name contains the text (`test`) |
| `--runner` | `auto`, `pytest`, `ctest`, `cargo`, `meson`, `make` (`test`) |

`-j` counts **packages**, not compile jobs. Dependency order is always honoured, and each package's own build may already compile in parallel, so a large value can oversubscribe the machine.

## Packages

| Command | What it does |
|---|---|
| `search <text>` | Search local, shipped and cached remote recipes |
| `list-packages` | List available recipes and the project's packages |
| `add <name>` | Add a package to `build.yaml`. `--version` pins one; `--force` adds a name with no recipe |
| `install` | Resolve, fetch and build all declared packages |
| `update-index` | Synchronise the local package index with the remote one |

See [Packages and Recipes](Packages-and-Recipes).

## Scaffolding

| Command | What it does |
|---|---|
| `init <name>` | Create a project using the getting-started template names. `--template` (default `rtos`), `--target` (default `generic`) |
| `new <name>` | Scaffold from a template by its full name. `--template`, `--board`, `--output-dir` |
| `generate-project` | Generate a stripped-down eos/eboot project for a hardware description |
| `generate-board` | Generate board, boot and build YAML from an MCU name, schematic, BOM or description |
| `generate-boot` | Generate eBoot C headers, linker scripts and a pack script from `boot.yaml` |

| `init --template` | `new --template` |
|---|---|
| `rtos` | `rtos-app` |
| `bare-metal` | `bare-metal` |
| `ble-sensor` | `ble-sensor` |
| `linux` | `linux-app` |
| `secure-boot` | `secure-boot` |
| `safety-critical` | `safety-critical` |

## Hardware

| Command | What it does |
|---|---|
| `analyze` | Analyse a text description or a design file and generate eos and eboot configuration |
| `receipts validate` | Verify pinned eCAD validation receipts |
| `pipeline --board <b>` | Run the end-to-end pipeline for a board. `--skip-build` stops after configs and SDK |

See [Hardware Analysis](Hardware-Analysis).

## Firmware, simulation and images

| Command | What it does |
|---|---|
| `firmware` | Build RTOS firmware. `--rtos zephyr\|freertos\|nuttx\|generic`, `--board` |
| `flash` | Flash an image. `--tool openocd\|pyocd\|nrfjprog\|esptool\|stflash`, `--target`, `--address`, `--reset-after` |
| `monitor` | Attach a serial monitor to the target |
| `sim` | Build the project for a QEMU machine and run it. `--platform`, `--timeout`, `--expect <regex>` |
| `qemu` | Build all packages and boot on QEMU as a sanity check. `--arch x86_64\|aarch64\|riscv64` |
| `platforms list` | List simulation platforms known to EoSim (needs the `eosim` package) |
| `system` | Build a Linux system image. `--format raw\|qcow2\|tar\|ext4\|squashfs`, `--size` |
| `package` | Assemble the built artifact into an eFirmware `.efw` image. `--load`, `--entry`, `--output` |
| `package-deliverable` | Package a deliverable ZIP for a hardware target |
| `sdk` | Generate a target-specific SDK. `--target`, `--output`, `--list` |

See [Firmware, Simulation and Images](Firmware-Simulation-and-Images).

## EoS workspace

| Command | What it does |
|---|---|
| `setup` | Clone the eos and eboot repositories into the local cache, or link local checkouts |
| `repos status` | Show URL, branch and cache path for each repository |
| `repos update [name]` | Pull cached repositories |
| `repos set-url`, `repos set-branch` | Change where a repository comes from |
| `repos link`, `repos unlink` | Use a local checkout, or go back to the cache |
| `integration` | Build all EoS packages together: eos, eboot, eni, eai, eipc. `--with-tests` |

See [EoS Integration](EoS-Integration).

## Models

| Command | What it does |
|---|---|
| `quantize` | **Contract only.** Validates arguments, prints the plan, writes nothing and exits 2 |
| `model register`, `list`, `pin`, `show`, `verify` | Manage the project-local quantized-model registry in `.ebuild/models.json` |
| `models` | List LLM models for the EoS AI layer |

## Exit behaviour worth knowing

- `ebuild test` fails when ctest, meson or cargo report that no tests ran, even if the runner exited 0, and when `--filter` matches none of the project's `test` targets. For `make test`, which has no standard summary, the runner's exit status decides.
- `ebuild sim` succeeds only if the guest produced output, or `--expect` matched.
- `ebuild quantize` exits 2 until a backend exists. It never writes a fake artifact.
- Missing prerequisites produce a one-line error with the fix, not a traceback:

```
Error: no eos checkout found. Run `ebuild setup` (or set EBUILD_EOS_PATH to an eos checkout).
```
