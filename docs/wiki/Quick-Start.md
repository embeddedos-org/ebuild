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
  OK    python             3.13.18
  OK    ninja              1.13.2
  OK    cmake              3.28.3
  OK    host compiler      13.3.0 (/usr/bin/gcc)
  OK    size               2.42
  OK    git                2.43.0
  warn  arm-none-eabi      not installed — no stm32f4, stm32h7, nrf52, nrf52840, rp2040, tms570 builds
  MISS  eos repo           not cloned at ~/.ebuild/repos/eos
  MISS  eboot repo         not cloned at ~/.ebuild/repos/eboot
```

`OK` rows are enough for host builds. `warn` rows are cross toolchains you only need for those targets. `MISS` rows matter when a project uses EoS or eBoot; `ebuild setup` fixes them ([EoS Integration](EoS-Integration)). `ebuild doctor --json` gives the same report for scripts.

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

Every Ninja build writes a `compile_commands.json` for your editor. When the project has an executable target and a `size` tool for its toolchain is installed, the build also ends with a flash and RAM size report.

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
