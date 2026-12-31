# Firmware, Simulation and Images

Beyond compiling, ebuild has commands for firmware, simulation, flashing, system images, packaging and SDKs. They differ a lot in maturity, so each section starts with its state.

| Command | State |
|---|---|
| `sim` | Works with prerequisites; runs on a QEMU stand-in |
| `firmware` | Dispatch implemented; not verified end to end |
| `flash`, `monitor` | Drive external tools; need hardware |
| `system` | Unit-tested; not verified end to end |
| `package` | Needs eFirmware's `efwtool` |
| `sdk` | Generates a target SDK |
| `quantize` | Contract only; exits 2 |

## The intended path, and where it stands

```mermaid
flowchart LR
  I["ebuild init"] --> B["ebuild build"]
  B --> S["ebuild sim<br/>QEMU stand-in"]
  S --> F["ebuild flash"]
  F --> M["ebuild monitor"]
  B --> P["ebuild package<br/>.efw"]
```

The project's own [golden-path document](https://github.com/embeddedos-org/ebuild/blob/master/docs/golden-path.md) is frank about the gaps: the simulation leg runs on QEMU rather than EoSim, the scaffolded app prints rather than blinks, and the full chain needs four installs, not one. No time-to-first-run claim is made.

## Simulate

**Needs:** an EoS checkout (`ebuild setup` or `EBUILD_EOS_PATH`), `arm-none-eabi-gcc` and `qemu-system-arm`.

```bash
ebuild init my-app --template rtos --target stm32f4
cd my-app
ebuild sim
ebuild sim --expect "consumer" --timeout 20
```

`sim` compiles EoS plus the project's first executable target for a QEMU machine and runs it.

| Board in `eos.yaml` | Runs on |
|---|---|
| `stm32f4`, `stm32h7`, `stm32l4`, `nrf52`, `nrf52840`, `rp2040`, `raspi-pico` | QEMU Cortex-M3 (`lm3s6965evb`) |
| `qemu_cortex_m3` | QEMU Cortex-M3 |
| `qemu_cortex_m33` | QEMU `mps2-an505`, Cortex-M33 with FPU |

> [!IMPORTANT]
> The Cortex-M3 machine is a **stand-in, not a model of your board**. A passing run shows that kernel and application logic execute. It says nothing about the board's peripherals or timing.

`sim` reports success only if the guest printed something, or the `--expect` regex matched. Without prerequisites it stops cleanly:

```
Error: no eos checkout found. Run `ebuild setup` (or set EBUILD_EOS_PATH to an eos checkout).
```

### Related commands

- `ebuild platforms list` reads **EoSim's** platform registry and marks the platforms `ebuild sim` can run. It needs the `eosim` package. Running a scaffolded ebuild project on EoSim itself does not exist yet.
- `ebuild qemu --arch x86_64|aarch64|riscv64` builds the EoS workspace and boots it on QEMU as a sanity check.

## RTOS firmware

```bash
ebuild firmware --rtos zephyr --board nrf52840dk_nrf52840
ebuild firmware --rtos freertos --board stm32f4
```

| `--rtos` | How it builds |
|---|---|
| `zephyr` | Through `west build` |
| `freertos` | CMake configure and build |
| `nuttx` | `make -C <source> BOARD=<board>` |
| `generic` | CMake configure and build |

The RTOS paths are tested with a stubbed subprocess, so the command lines are checked but no real Zephyr, FreeRTOS or NuttX build has been verified end to end.

## Flash and monitor

```bash
ebuild flash --tool openocd --target stm32f4 --address 0x08000000 --reset-after
ebuild monitor
```

Supported tools: `openocd`, `pyocd`, `nrfjprog`, `esptool`, `stflash`. Defaults can live in the `flash:` section of `build.yaml`; `--no-runner-args` clears runner arguments from config and environment. A board recorded with `ebuild configure --board` is reused here.

`ebuild monitor` prints what the board sends over its serial port until you press Ctrl-C. It only receives; it does not send what you type. It needs `pyserial`, which installing ebuild does not install:

```bash
pip install pyserial                              # in the same Python environment as ebuild
ebuild monitor                                    # use the only board connected
ebuild monitor --port /dev/ttyUSB0 --baud 9600    # name the port and speed
```

- **Port:** without `--port`, ebuild looks for `/dev/ttyUSB*`, `/dev/ttyACM*`, `/dev/tty.usb*` and, on Windows, USB `COM` ports. If it finds none, or more than one, it exits `1` and asks for `--port`.
- **Baud rate:** the default is 115200. It is not read from the board configuration, so pass `--baud` if your firmware uses another speed.

## Linux system images

```bash
ebuild system --format ext4 --size 512
```

Formats: `raw`, `qcow2`, `tar`, `ext4`, `squashfs`. The implementation in `ebuild/system/` covers the root filesystem, kernel and image assembly. It is unit-tested and not verified end to end. Settings come from the `system:` section of `build.yaml`.

## eFirmware packages

```bash
ebuild package --load 0x08000000 --entry 0x08000100 --output my-app.efw
```

Assembles the built artifact into an eFirmware `.efw` image through eFirmware's `efwtool`. `ebuild package-deliverable` produces a deliverable ZIP for a hardware target.

## SDKs

```bash
ebuild sdk --list
ebuild sdk --target stm32f4 --output sdk-out/
```

`sdk --list` at this commit:

| Target | Arch | Vendor | SoC | CPU | Class |
|---|---|---|---|---|---|
| `am64x` | aarch64 | TI | AM6442 | cortex-a53 | soc |
| `imx8m` | aarch64 | NXP | i.MX8M | cortex-a53 | soc |
| `malta` | mipsel | MIPS | Malta | 24kf | devboard |
| `nrf52` | arm | Nordic | nRF52840 | cortex-m4 | mcu |
| `qemu_virt` | x86_64 | QEMU | q35 | generic | virtual |
| `raspi3` | aarch64 | Broadcom | BCM2837 | cortex-a53 | sbc |
| `raspi4` | aarch64 | Broadcom | BCM2711 | cortex-a72 | sbc |
| `riscv_virt` | riscv64 | QEMU | virt | rv64gc | virtual |
| `rp2040` | arm | RPi | RP2040 | cortex-m0plus | mcu |
| `sifive_u` | riscv64 | SiFive | FU740 | u74 | sbc |
| `stm32f4` | arm | ST | STM32F407 | cortex-m4 | mcu |
| `stm32h7` | arm | ST | STM32H743 | cortex-m7 | mcu |
| `vexpress` | arm | ARM | VExpress | cortex-a15 | devboard |
| `x86_64` | x86_64 | Generic | x86_64 | generic | pc |

A target in this list is one the SDK generator knows how to describe. It is not a statement that EoS has been run on that hardware.

## Model quantization

```bash
ebuild quantize --model mobilenet.tflite --format int8 \
  --calibration data/calib/ --target cmsis-nn --validate
```

> [!CAUTION]
> **Backends are not implemented.** The command validates arguments, prints the plan, writes nothing and exits 2. It never produces a fake artifact.

The registry around it does work: `ebuild model register|list|pin|show|verify` records quantized artifacts in `.ebuild/models.json` with content hash, target, format and calibration-data hash, so a build can pin `model@sha256:…`. Details: [`docs/quantize.md`](https://github.com/embeddedos-org/ebuild/blob/master/docs/quantize.md).

## What was verified for this page

`init`, `sdk --list` and the clean failure of `sim` and `platforms list` were run. `sim`, `firmware`, `flash`, `system` and `package` were **not run**: the environment had no Arm toolchain, QEMU, EoS checkout, hardware or `efwtool`.
