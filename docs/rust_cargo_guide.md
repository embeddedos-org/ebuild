# Rust / Cargo Backend Guide

ebuild fully supports **Rust projects** through the Cargo backend.

## Prerequisites

Install Rust toolchain:

```bash
# Any platform — rustup installs Rust + Cargo
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh

# Verify
rustc --version
cargo --version

# For embedded targets, add cross-compilation support
rustup target add thumbv7em-none-eabihf    # ARM Cortex-M4/M7
rustup target add riscv32imc-unknown-none-elf  # RISC-V 32
rustup target add aarch64-unknown-linux-gnu    # ARM64 Linux
```

## Quick Start

```bash
# Create a Rust project
cargo init my-firmware
cd my-firmware

# ebuild always reads build.yaml, and cargo init does not create one
printf 'name: my-firmware\n' > build.yaml

# Build with ebuild (auto-detects Cargo.toml)
ebuild build

# Or explicitly select cargo backend
ebuild build --backend cargo
```

## build.yaml for Rust Projects

```yaml
project:
  name: my-firmware
  version: "0.1.0"

backend: cargo

backend_config:
  release: true                    # adds --release
```

ebuild runs `cargo build`, plus `--release` when `backend_config.release` is
true. It passes nothing else to Cargo: there is no `cargo:` section in
`build.yaml`, and the target triple and features are not read from it. Set
them in Cargo's own files instead:

```toml
# .cargo/config.toml
[build]
target = "thumbv7em-none-eabihf"   # cross-compile for Cortex-M
```

```toml
# Cargo.toml
[features]
default = ["hal-stm32h7", "rtos"]
```

## Cross-Compilation for Embedded

```bash
# Build for ARM Cortex-M7 (STM32H7)
# .cargo/config.toml: [build] target = "thumbv7em-none-eabihf"
ebuild build --backend cargo
# Runs: cargo build --release   (Cargo picks the target from .cargo/config.toml)

# Build for RISC-V 32
# .cargo/config.toml: [build] target = "riscv32imc-unknown-none-elf"
ebuild build --backend cargo
```

## Rust + EoS Integration

A Rust project can use EoS services via FFI bindings:

```rust
// src/main.rs
#![no_std]
#![no_main]

use core::panic::PanicInfo;

extern "C" {
    fn eos_gpio_write(port: u32, pin: u32, value: u32) -> i32;
    fn eos_uart_send(port: u32, data: *const u8, len: u32) -> i32;
}

#[no_mangle]
pub extern "C" fn main() -> ! {
    unsafe {
        eos_gpio_write(0, 13, 1);  // LED on
        let msg = b"Hello from Rust on EoS\n";
        eos_uart_send(0, msg.as_ptr(), msg.len() as u32);
    }
    loop {}
}

#[panic_handler]
fn panic(_info: &PanicInfo) -> ! { loop {} }
```

## Rust + eboot Integration

Rust firmware can be signed and booted by eboot:

```bash
# Build Rust firmware
cargo build --release --target thumbv7em-none-eabihf

# Convert to binary
arm-none-eabi-objcopy -O binary \
  target/thumbv7em-none-eabihf/release/my-firmware firmware.bin

# Pack as an eBoot image. Use your board's slot A address, for example
# EBOOT_SLOT_A_ADDR from _generated/eboot_flash_layout.h
python core/eboot/tools/imgpack.py --input firmware.bin --output firmware.eimg \
  --version 1.0.0 --load-addr <slot-A-address> --entry-addr <slot-A-address>

# Sign it (signs firmware.eimg in place)
python core/eboot/tools/sign_image.py --image firmware.eimg --method ed25519 \
  --key signing_key.pem

# Upload to slot A over UART
python core/eboot/tools/uart_recovery.py --port /dev/ttyUSB0 upload --slot A \
  --image firmware.eimg
```

The `pack_image.sh` that `ebuild analyze` and `ebuild generate-boot` write
only adds an eBoot header and hash; it does not sign, even though it accepts
a key argument.

## Cargo Backend API

There is no separate Cargo backend class. Cargo is one of the external
backends of `BackendDispatcher` in `ebuild/build/dispatch.py`:

```python
from pathlib import Path
from ebuild.build.dispatch import BackendDispatcher

dispatcher = BackendDispatcher(Path("my-firmware"), Path("_build"))

# cargo build --release   (dry_run=True logs the command instead of running it)
dispatcher.build(backend="cargo", config={"release": True})
```

Run the tests with `ebuild test --runner cargo`, which runs `cargo test`.

## Supported Rust Targets

| Target Triple | Architecture | Use Case |
|---|---|---|
| `thumbv7em-none-eabihf` | ARM Cortex-M4/M7 | STM32, nRF52 |
| `thumbv7m-none-eabi` | ARM Cortex-M3 | STM32F1/F2 |
| `thumbv6m-none-eabi` | ARM Cortex-M0/M0+ | RP2040, STM32F0 |
| `riscv32imc-unknown-none-elf` | RISC-V 32 | ESP32-C3, GD32V |
| `aarch64-unknown-linux-gnu` | ARM64 Linux | RPi4, i.MX8 |
| `x86_64-unknown-linux-gnu` | x86_64 Linux | Servers, QEMU |
