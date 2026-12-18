# Quick Start

Install ebuild, check your machine, and build a first program. About five minutes; no hardware needed.

## 1. What you need

| Tool | Notes |
|---|---|
| Python 3.8 or newer | `pyproject.toml` sets the floor at 3.8. CI runs 3.11, 3.12 and 3.13 |
| A C compiler | `gcc` or `clang` |
| Ninja | A `ninja` binary on `PATH`, or the `ninja` pip package, which is installed automatically as a fallback |
| Git | For cloning |

## 2. Install

```bash
git clone https://github.com/embeddedos-org/ebuild.git
cd ebuild
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
ebuild --version        # ebuild, version 3.0.1
```

A virtual environment avoids the "externally managed environment" error on recent distributions. Alternatively, `./install.sh` puts `ebuild` on your `PATH` and `./install.sh --check` verifies it.

> [!NOTE]
> The PyPI name is `embeddedos-ebuild`. `pip install ebuild` installs an unrelated project.

## 3. Check your environment

```bash
ebuild doctor
```

```
=== ebuild — Environment ===
  OK    python             3.13.18 (/usr/bin/python3)
  OK    ninja              1.13.2 (/usr/bin/ninja)
  OK    cmake              3.28.3 (/usr/bin/cmake)
  OK    host compiler      13.3.0 (/usr/bin/gcc)
  OK    size               2.42 (/usr/bin/size)
  OK    git                2.43.0 (/usr/bin/git)
  warn  aarch64-linux-gnu  not installed — no rpi4, am64x builds
  warn  arm-none-eabi      not installed — no stm32f4, stm32h7, nrf52, nrf52840, rp2040, tms570 builds
  warn  xtensa-esp32-elf   not installed — no esp32 builds
  MISS  eos repo           not cloned at ~/.ebuild/repos/eos
  MISS  eboot repo         not cloned at ~/.ebuild/repos/eboot

2 problem(s) will stop a build:
  - eos repo: run `ebuild setup`
  - eboot repo: run `ebuild setup`

Optional, for other targets:
  - install the aarch64-linux-gnu toolchain to target rpi4, am64x
  - install the arm-none-eabi toolchain to target stm32f4, stm32h7, nrf52, nrf52840, rp2040, tms570
  - install the xtensa-esp32-elf toolchain to target esp32
```

`OK` rows are enough for host builds. `warn` rows are cross toolchains you only need for those targets. Any `MISS` row makes `ebuild doctor` exit 1, so on a fresh machine it exits 1 until the eos and eboot repos are cloned; `ebuild setup` fixes them ([EoS Integration](EoS-Integration)). Host builds of projects that do not use EoS or eBoot work regardless. `ebuild doctor --json` gives the same report for scripts.

## 4. Build the example

```bash
cd examples/hello_world
ebuild info
```

```
=== ebuild — Project Info ===
[info] Project : hello_world
[info] Version : 1.0.0
[info] Compiler: gcc (arch: x86_64)

=== Targets ===
   hello (executable)

=== Build Order ===
   1. hello
```

```bash
ebuild build
```

```
[info] Auto-detected backend: ninja
[ok] Generated _build/build.ninja
[ok] Generated _build/compile_commands.json
[ok] Build completed successfully.

[info] EmbeddedOS Build
[info]   OK   toolchain            gcc
[info]   OK   board configuration  host (no board recorded)
[info]   OK   hello                executable
[info]   Flash:     1.9 KB
[info]   RAM  :      608 B
```

```bash
./_build/hello
# Hello from EoS Build System!
```

Every build writes a `compile_commands.json` for your editor and ends with a flash and RAM size report.

## 5. Everyday commands

```bash
ebuild info             # what ebuild parsed from build.yaml
ebuild build            # resolve and build
ebuild build -j 4       # build independent packages concurrently
ebuild test             # build and run the project's tests
ebuild clean            # remove the build directory
ebuild doctor           # check the host environment
```

## 6. Scaffold a project of your own

```bash
ebuild init my-app --template rtos --target stm32f4
```

This creates `README.md`, `build.yaml`, `eos.yaml`, `src/main.c` and `tests/test_main.c`. The scaffold targets `arm-none-eabi` and uses EoS, so building it needs the Arm toolchain and an EoS checkout. For a project that builds on any host right now, follow [Your First Project](Your-First-Project).

## Where next

| Goal | Page |
|---|---|
| Write a real `build.yaml` | [Your First Project](Your-First-Project) |
| Every key explained | [Build File Reference](Build-File-Reference) |
| Every command | [Command Reference](Command-Reference) |
| Something failed | [FAQ](FAQ) |

The repository's own walkthrough is [`demo.md`](https://github.com/embeddedos-org/ebuild/blob/master/demo.md).
