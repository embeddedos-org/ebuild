# EoS AI — Hardware Analysis Guide

## Overview

The EoS AI module in ebuild analyzes hardware designs and generates all
configs needed to build an embedded operating system (eos) and bootloader (eboot).

**No server needed. No API key. No pip install. Just Python 3.9+.**

## Quick Start

```bash
cd ebuild/

# From a simple text prompt
python test_full_pipeline.py --text "STM32H7 with UART SPI I2C CAN WiFi BLE 2MB flash"

# From a hardware design file
python test_full_pipeline.py hardware/board/sample_iot_gateway.yaml

# From any text/YAML/KiCad/BOM file
python test_full_pipeline.py my_board_design.txt
```

## What it generates

From a single hardware description, the pipeline produces:

| Output File | Purpose | Used By |
|---|---|---|
| `board.yaml` | Board definition (MCU, arch, peripherals) | eos build |
| `boot.yaml` | Flash layout, boot policy, signing config | eboot build |
| `eos_product_config.h` | C header with `EOS_ENABLE_*` flags | eos compile |
| `eboot_flash_layout.h` | C header with flash addresses/sizes | eboot compile |

## Supported MCUs

The built-in rule engine recognizes these MCU families:

| MCU | Architecture | Core | Vendor |
|---|---|---|---|
| STM32F4 | ARM | Cortex-M4 | ST |
| STM32H7 | ARM | Cortex-M7 | ST |
| nRF52 | ARM | Cortex-M4F | Nordic |
| ESP32 | Xtensa | LX6 | Espressif |
| RP2040 | ARM | Cortex-M0+ | Raspberry Pi |
| i.MX8M | ARM64 | Cortex-A53 | NXP |

## Supported Peripherals

24 peripheral types are detected from text:

UART, SPI, I2C, CAN, USB, ADC, DAC, PWM, Timer, GPIO,
Ethernet, WiFi, BLE, Camera, Display, Motor, Watchdog,
RTC, DMA, NFC, GPS/GNSS, IMU, Audio, SDIO

## Example: Text Prompt → Full Build

Input:
```
"nRF52 with BLE, SPI, I2C, 512KB flash, 256KB RAM, 64 MHz"
```

Output:
```
MCU:         NRF52 (cortex-m4f, Nordic)
Flash:       512KB
RAM:         256KB
Peripherals: BLE, SPI, I2C
EOS_ENABLE:  EOS_ENABLE_BLE, EOS_ENABLE_SPI, EOS_ENABLE_I2C

eboot flash layout:
  Stage-0:   0x0000 (16KB)
  Stage-1:   0x4000 (64KB)
  Bootctl:   0x14000 (4KB × 2)
  Slot A:    0x16000 (212KB)
  Slot B:    0x4B000 (212KB)

Build commands:
  cmake -B build -DEOS_PRODUCT=iot     # build eos
  cmake -B build -DEBLDR_BOARD=nrf52   # build eboot
```

## Architecture

```
Hardware Design (text / YAML / KiCad / BOM)
         │
    ┌────▼────────────────┐
    │ EosHardwareAnalyzer  │  MCU detection + peripheral extraction
    │ (rule engine)        │  no server, no API
    └────┬────────────────┘
         │ HardwareProfile
    ┌────▼────────────────┐
    │ EosConfigGenerator   │  board.yaml + boot.yaml + build.yaml
    │                      │  eos_product_config.h
    └────┬────────────────┘
         │
    ┌────▼────────────────┐
    │ EosConfigValidator   │  checks against eos/schemas + eboot/configs
    └────┬────────────────┘
         │
    ┌────▼────────────────┐
    │ EosBootIntegrator    │  eboot_flash_layout.h + linker script
    └────┬────────────────┘
         │
    Ready to build eos + eboot
```

## Complete End-to-End Worked Example

### Input

```
"nRF52840 BLE sensor with I2C temperature and SPI flash, 1MB flash, 256KB RAM"
```

### Step 1: Run the analyzer

```bash
cd ebuild/
python test_full_pipeline.py --text "nRF52840 BLE sensor with I2C temperature and SPI flash, 1MB flash, 256KB RAM"
```

### Step 2: Generated `board.yaml`

```yaml
board:
  name: nrf52840
  mcu: NRF52840
  family: nRF52
  arch: arm
  core: cortex-m4f
  vendor: Nordic
  clock_hz: 0
  memory:
    flash: 1048576
    ram: 262144
  peripherals:
  - name: SPI
    type: spi
    bus: ''
  - name: I2C
    type: i2c
    bus: ''
  - name: BLE
    type: ble
    bus: ''
  features: []
```

Only the peripherals named in the sentence are listed. The sentence gives no
clock speed, so `clock_hz` is `0`; add "64 MHz" to the description to fill it in.

### Step 3: Generated `boot.yaml`

```yaml
boot:
  board: nrf52840
  arch: arm
  flash_base: '0x00000000'
  flash_size: 1048576
  layout:
    stage0:
      offset: '0x00000000'
      size: 16384
    stage1:
      offset: '0x4000'
      size: 65536
    bootctl_primary:
      offset: '0x14000'
      size: 4096
    bootctl_backup:
      offset: '0x15000'
      size: 4096
    slot_a:
      offset: '0x16000'
      size: 479232
    slot_b:
      offset: '0x8b000'
      size: 479232
  policy:
    max_boot_attempts: 3
    watchdog_timeout_ms: 5000
    require_signature: true
    anti_rollback: true
  image:
    header_version: 1
    hash_algo: sha256
    sign_algo: ed25519
```

Sizes are in bytes. The two application slots split what is left after stage 0,
stage 1 and the two boot-control blocks, so each is 479232 bytes (468 KB) here.

### Step 4: Generated `eos_product_config.h`

```c
/* Auto-generated EoS product config for NRF52840 */
#ifndef EOS_GENERATED_CONFIG_H
#define EOS_GENERATED_CONFIG_H

#define EOS_PRODUCT_NAME    "nrf52840"
#define EOS_MCU             "NRF52840"
#define EOS_ARCH            "arm"
#define EOS_CORE            "cortex-m4f"
#define EOS_VENDOR          "Nordic"
#define EOS_CLOCK_HZ         0
#define EOS_FLASH_SIZE       1048576
#define EOS_RAM_SIZE         262144

#define EOS_ENABLE_BLE               1
#define EOS_ENABLE_I2C               1
#define EOS_ENABLE_SPI               1

#endif /* EOS_GENERATED_CONFIG_H */
```

One `EOS_ENABLE_*` line is written per detected peripheral; nothing is written
for peripherals that were not detected.

### Step 5: Generated `eboot_flash_layout.h`

```c
/* Auto-generated by ebuild — eboot flash layout */
#ifndef EBOOT_FLASH_LAYOUT_H
#define EBOOT_FLASH_LAYOUT_H

#define EBOOT_FLASH_BASE        0x0
#define EBOOT_FLASH_SIZE        1048576

#define EBOOT_STAGE0_OFFSET  0x0
#define EBOOT_STAGE0_ADDR    (0x0 + 0x0)
#define EBOOT_STAGE0_SIZE    16384

#define EBOOT_STAGE1_OFFSET  0x4000
#define EBOOT_STAGE1_ADDR    (0x0 + 0x4000)
#define EBOOT_STAGE1_SIZE    65536

#define EBOOT_BOOTCTL_PRIMARY_OFFSET  0x14000
#define EBOOT_BOOTCTL_PRIMARY_ADDR    (0x0 + 0x14000)
#define EBOOT_BOOTCTL_PRIMARY_SIZE    4096

#define EBOOT_BOOTCTL_BACKUP_OFFSET  0x15000
#define EBOOT_BOOTCTL_BACKUP_ADDR    (0x0 + 0x15000)
#define EBOOT_BOOTCTL_BACKUP_SIZE    4096

#define EBOOT_SLOT_A_OFFSET  0x16000
#define EBOOT_SLOT_A_ADDR    (0x0 + 0x16000)
#define EBOOT_SLOT_A_SIZE    479232

#define EBOOT_SLOT_B_OFFSET  0x8b000
#define EBOOT_SLOT_B_ADDR    (0x0 + 0x8b000)
#define EBOOT_SLOT_B_SIZE    479232

#define EBOOT_MAX_BOOT_ATTEMPTS 3
#define EBOOT_WATCHDOG_MS       5000
#define EBOOT_REQUIRE_SIGNATURE 1
#define EBOOT_ANTI_ROLLBACK     1

#endif /* EBOOT_FLASH_LAYOUT_H */
```

### Step 6: Build everything

```bash
# Copy generated config into eos
cp _generated/eos_product_config.h ../eos/include/eos/eos_product_config.h

# Build eos firmware
cd ../eos
cmake -B build -DEOS_PRODUCT=iot
cmake --build build

# Build eboot bootloader
cd ../eboot
cmake -B build -DEBLDR_BOARD=nrf52
cmake --build build

# Sign firmware
cd tools
python3 sign_image.py --generate-key sensor-key.pem
python3 sign_image.py --key sensor-key.pem \
  --input ../../eos/build/firmware.bin \
  --output signed-sensor-fw.bin

# Flash
nrfjprog --program ../build/eboot.hex --chiperase
nrfjprog --program signed-sensor-fw.hex --verify
nrfjprog --reset
```

### Summary

From a single text description, the pipeline generated:
1. **board.yaml** — MCU, memory, and peripheral definitions
2. **boot.yaml** — flash layout and boot policy
3. **eos_product_config.h** — C header with enable flags (5 peripherals enabled, 16 disabled)
4. **eboot_flash_layout.h** — C header with flash addresses for bootloader

Total: **4 files** from **1 sentence of input**. No server, no API key.

---

## Optional: LLM Enhancement

The pipeline generates an `llm_prompt.txt` file you can paste into any LLM
for deeper analysis:

- Board-specific RTOS recommendation
- Optimal memory map with MPU regions
- Detailed pin assignments
- Power domain analysis

Supported LLMs (all optional):
- Local: Ollama, llama.cpp, LM Studio
- Cloud: OpenAI, Anthropic, Grok, Gemini

`ebuild analyze --llm` calls `LLMClient.auto()` (Ollama on localhost, then
`OPENAI_API_KEY`, then `EOS_LLM_API_KEY` + `EOS_LLM_URL`). A failed call
leaves the rule-engine profile in place and prints a warning; it does not
report LLM analysis as complete. The generated `llm_prompt.txt` remains
available for a manual paste.
