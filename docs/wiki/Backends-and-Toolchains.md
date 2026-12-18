# Backends and Toolchains

ebuild does not replace native build systems. It either generates a Ninja build itself or hands the project to the build system it already has.

## Backend selection

With `backend: auto` (the default), ebuild looks in the project directory, in this order:

```mermaid
flowchart TD
  S["Project directory"] --> A{"CMakeLists.txt?"}
  A -->|yes| CM["cmake"]
  A -->|no| B{"meson.build?"}
  B -->|yes| ME["meson"]
  B -->|no| C{"Cargo.toml?"}
  C -->|yes| CA["cargo"]
  C -->|no| D{"Kconfig or Kbuild?"}
  D -->|yes| KB["kbuild"]
  D -->|no| E{"Makefile?"}
  E -->|yes| MK["make"]
  E -->|no| NJ["ninja<br/>generated from build.yaml"]
```

Force one with `backend:` in `build.yaml` or `--backend` on the command line:

```bash
ebuild build --backend cmake
```

| Backend | Who owns the targets | Typical use |
|---|---|---|
| `ninja` | `build.yaml` | New C projects described entirely in ebuild |
| `cmake` | `CMakeLists.txt` | EoS, eBoot and most existing C projects |
| `make` | `Makefile` | Legacy projects; the eIPC layer |
| `meson` | `meson.build` | Meson projects |
| `cargo` | `Cargo.toml` | Rust components ([guide](https://github.com/embeddedos-org/ebuild/blob/master/docs/rust_cargo_guide.md)) |
| `kbuild` | `Kconfig` / `Kbuild` | Linux kernel builds |

Buildroot appears in the package description but has no implementation in `ebuild/`.

## The Ninja backend

When `build.yaml` owns the targets, ebuild writes two files into the build directory and runs Ninja:

| File | Purpose |
|---|---|
| `_build/build.ninja` | The build graph |
| `_build/compile_commands.json` | For editors, clangd and static analysers |

Things it gets right:

- **Header changes rebuild.** The compile rule passes `-MMD -MF` and declares the depfile, so Ninja learns which headers each object includes. `build.yaml` lists only sources.
- **Archives are recreated.** A `static_library` is rebuilt by a small helper (`ebuild/build/recreate_archive.py`) so objects removed from the target cannot linger in the `.a`. This helper runs with the Python interpreter at build time.
- **Ninja is found either way.** A `ninja` binary on `PATH` is preferred; `python -m ninja` is the fallback.
- **Sizes are reported.** A Ninja-backend build with an `executable` target ends with flash and RAM figures for its first executable, when a `size` tool for the toolchain is found (`<target>-size` for a cross build; there is no host fallback). Builds through an external backend print no size report.

## Toolchains

Five toolchains are predefined in [`ebuild/build/toolchain.py`](https://github.com/embeddedos-org/ebuild/blob/master/ebuild/build/toolchain.py):

| Name | Prefix | For |
|---|---|---|
| `host` | — | The machine you are on |
| `arm-none-eabi` | `arm-none-eabi-` | Arm bare metal: Cortex-M and Cortex-R |
| `aarch64-linux-gnu` | `aarch64-linux-gnu-` | 64-bit Arm Linux |
| `riscv64-linux-gnu` | `riscv64-linux-gnu-` | RISC-V 64 Linux |
| `xtensa-esp32-elf` | `xtensa-esp32-elf-` | ESP32 |

Select one by name:

```yaml
toolchain:
  target: arm-none-eabi
```

Or spell it out:

```yaml
toolchain:
  compiler: gcc
  prefix: arm-none-eabi-
  arch: arm
  sysroot: /opt/sysroots/cortexm
  extra_cflags: ["-mcpu=cortex-m4", "-mthumb"]
```

> [!IMPORTANT]
> A cross configuration never degrades to the host compiler. An unknown `target`, or a compiler missing from `PATH`, stops the build with an error that names the fix.

```
[error] Toolchain error: toolchain target 'arm-none-eabi' resolves to 'arm-none-eabi-gcc',
which was not found on PATH. Install the toolchain or fix 'toolchain.target'.
```

### Installing cross compilers

```bash
# Ubuntu / Debian
sudo apt install gcc-arm-none-eabi
sudo apt install gcc-aarch64-linux-gnu
sudo apt install gcc-riscv64-linux-gnu

# macOS
brew install --cask gcc-arm-embedded
```

`ebuild doctor` lists which toolchains it found and which boards each one unlocks.

## Boards and toolchains

| Toolchain | Boards `doctor` associates with it |
|---|---|
| `arm-none-eabi` | `stm32f4`, `stm32h7`, `nrf52`, `nrf52840`, `rp2040`, `tms570` |
| `aarch64-linux-gnu` | `rpi4`, `am64x` |
| `xtensa-esp32-elf` | `esp32` |

Record a board once:

```bash
ebuild configure --board stm32f4
ebuild build
```

`configure --board` writes `system.board` into the project's `eos.yaml`, and exits 1 if there is no `eos.yaml` (run it in a project made by `ebuild new`). After that, `ebuild sim` uses the board as its default platform, and `ebuild build` shows it in the build summary and checks the size report against its flash and RAM capacity. The board does **not** pick a toolchain; set `toolchain.target` in `build.yaml` for that. `ebuild flash` and `ebuild firmware` do not read it.

## Parallelism

`ebuild build -j N` builds up to N independent **packages** at once. A package starts only when everything it depends on has finished. The default is 1. Since each package's own build may already use several compile jobs, raise `-j` with care.

## Plugins

ebuild loads plugins registered under the `ebuild.plugins` entry-point group at startup. A plugin subclasses the base in [`ebuild/plugins/base.py`](https://github.com/embeddedos-org/ebuild/blob/master/ebuild/plugins/base.py) and may implement:

| Hook | Called |
|---|---|
| `on_pre_build(context)` | Before a build |
| `on_post_build(context, result)` | After a build |
| `on_package_resolve(name, version)` | When a package is resolved |
| `on_hardware_analyze(profile)` | After hardware analysis |

[`docs/guides/customization.md`](https://github.com/embeddedos-org/ebuild/blob/master/docs/guides/customization.md) has a worked example.
