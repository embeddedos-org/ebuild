# FAQ

## About ebuild

### What is it?

A Python build tool for embedded projects. One `build.yaml` describes the project; ebuild resolves the graph, picks a toolchain and drives a backend. See [Home](Home).

### Is this Gentoo's ebuild?

No. The name is shared and nothing else is. It is also unrelated to the `ebuild` package on PyPI; this tool is published as `embeddedos-ebuild`.

### Does it replace CMake?

No. If the project has a `CMakeLists.txt`, `Makefile`, `meson.build`, `Cargo.toml` or Kbuild files, ebuild dispatches to that build system. It generates Ninja itself only when `build.yaml` owns the targets. See [Backends and Toolchains](Backends-and-Toolchains).

### How is it different from the `eos` command?

`eos` is a C program inside the eos repository, driven by `eos.yaml`. `ebuild` is this Python tool, driven by `build.yaml`. They are separate.

### Which Python do I need?

3.8 or newer according to `pyproject.toml`. CI tests 3.11, 3.12 and 3.13, so those are the safest choices.

### Does it work on Windows and macOS?

CI runs the test suite (`tests/`) on Linux, macOS and Windows. No layer is excluded on Windows; a handful of individual tests skip themselves there. The eOSuite layer's own tests under `layers/eosuite/` are not run by CI on any platform, and `mypy` skips `layers/` on all three.

### What is finished?

Host and cross builds, packages, scaffolding and hardware analysis are solid. Firmware and system images are partial. Simulation uses a QEMU stand-in. Quantization is a contract only. [Feature Status](Feature-Status) has the full table.

### Which commit does this wiki describe?

`master` at [`e224ecf`](https://github.com/embeddedos-org/ebuild/commit/e224ecff056e165799e19930d57cb04237744ad6) (11 Dec 2026).

## Installing

### `pip install ebuild` installed something else

That is a different project. Install from a clone with `pip install -e .`, or use the name `embeddedos-ebuild`.

### "externally-managed-environment"

Use a virtual environment: `python3 -m venv .venv && source .venv/bin/activate`.

### "setup.py or setup.cfg not found … editable mode"

Your pip is too old for `pyproject.toml`-only editable installs. Run `python3 -m pip install --upgrade pip` and retry.

### `ebuild: command not found`

Activate the virtual environment you installed into, or run `./install.sh` to put the command on your `PATH`. `python -m ebuild` also works.

## Building

### "unknown toolchain target"

`toolchain.target` must be one of `host`, `arm-none-eabi`, `aarch64-linux-gnu`, `riscv64-linux-gnu`, `xtensa-esp32-elf`. Check the spelling.

### "…resolves to 'arm-none-eabi-gcc', which was not found on PATH"

Install the cross compiler (`sudo apt install gcc-arm-none-eabi`). ebuild will not fall back to the host compiler. `ebuild doctor` shows which toolchains it can see.

### "Target 'x' depends on unknown target 'y'"

`depends` refers to other targets in the same `build.yaml`. For a package, use `uses`.

### "Found duplicate target name(s)"

Target names must be unique within the file.

### I changed a header and nothing rebuilt

It should rebuild: the Ninja rules use compiler depfiles. If it does not, check that your compiler is GCC-compatible, then run `ebuild clean` and build again.

### `ebuild build -j 8` is not faster

`-j` counts independent packages built at once, not compile jobs. A single-package project gains nothing from it.

### Ninja is not installed

The pip package `ninja` is a dependency and is used through `python -m ninja` when no binary is on `PATH`.

### Where is the output?

In `_build/` by default, with `build.ninja` and `compile_commands.json`. Change it with `--build-dir`.

## Testing

### "ebuild test drives the project's own runner. Add one of: …"

ebuild found nothing to run. Add a `type: test` target to `build.yaml`, or a `tests/` directory for pytest, CMake tests with `add_test()`, a `test` Makefile target, a `Cargo.toml` or a `meson.build`.

### The tests "passed" in ctest but ebuild reports a failure

ctest exits 0 when it finds no tests. ebuild treats a run with no tests as a failure on purpose.

## Packages

### "Package 'zlib' v1.2.13 not found in registry"

The pinned version has no recipe. Run `ebuild list-packages` and pin a version that exists. `examples/with_packages` has this mismatch; use `1.3.1`.

### A download fails

Check network access to the recipe's `url`. Behind a proxy that blocks archive hosts, `ebuild install` cannot fetch sources.

### Checksum mismatch

The fetcher refuses archives that do not match the recipe's `sha256:`. Do not edit the checksum to make it pass unless you have verified the new archive.

## EoS, simulation and hardware

### "no eos checkout found"

Run `ebuild setup`, or point `EBUILD_EOS_PATH` at an existing checkout. See [EoS Integration](EoS-Integration).

### "EoSim is not installed"

`ebuild platforms` needs the `eosim` package:
`pip install 'embeddedos-eosim @ git+https://github.com/embeddedos-org/EoSim'`

### Does `ebuild sim` simulate my board?

No. Cortex-M boards run on a generic QEMU Cortex-M3 machine as a stand-in. It checks that the code runs, not how your board's peripherals behave.

### My `rtos` project does not blink an LED

The template is a producer/consumer demo that prints. A blink template is listed as follow-on work.

### `ebuild quantize` exits 2

By design: no quantization backend exists yet, and the command will not write a fake artifact.

### The analyzer warned "Flash size not specified or zero"

The input did not state memory sizes. Add them (for example "1MB flash, 256KB RAM") or edit `board.yaml` before using the generated boot layout.

### Can I trust the generated board files?

Treat them as a reviewed starting point. They come from a rule engine and are not verified against your hardware.

## Contributing

### How do I contribute?

Read [Development](Development). Commits need a DCO sign-off (`git commit -s`) and Conventional Commit messages.

### How do I report a security issue?

By email, privately. See [Security](Security).
