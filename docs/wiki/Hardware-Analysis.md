# Hardware Analysis

Describe a board in a sentence, or hand ebuild a schematic, and it generates the configuration files EoS and eBoot need.

## One sentence in, nine files out

```bash
ebuild analyze "nRF52840 BLE sensor with I2C temperature, SPI flash, 1MB flash, 256KB RAM"
```

```
=== ebuild — Hardware Analysis ===
[info] MCU: NRF52840 (cortex-m4f)
[info] Arch: arm
[info] Peripherals: 3 detected
[info]   - spi: SPI
[info]   - i2c: I2C
[info]   - ble: BLE
[info] Confidence: 80%
[ok]   board: _generated/board.yaml
[ok]   boot: _generated/boot.yaml
[ok]   build: _generated/build.yaml
[ok]   eos_config: _generated/eos_product_config.h
[info] Validation: PASS (0 errors, 1 warnings)
  WARN  [build.yaml] targets: No build targets defined
[ok]   flash_layout_h: _generated/eboot_flash_layout.h
[ok]   linker_fragment: _generated/eboot_memory.ld
[ok]   pack_script: _generated/pack_image.sh
[ok]   cmake_defs: _generated/eboot_config.cmake
[ok] Analysis complete.
```

```mermaid
flowchart LR
  subgraph In["Inputs"]
    T["Text description"]
    K["KiCad .kicad_sch"]
    E["Eagle .sch"]
    B["BOM .csv"]
    Y["YAML description"]
  end
  In --> A["Analyzer<br/>rule engine + MCU database"]
  A --> P["Hardware profile"]
  P --> V["Validator"]
  V --> O1["board.yaml · boot.yaml · build.yaml"]
  V --> O2["eos_product_config.h"]
  V --> O3["eboot_flash_layout.h · eboot_memory.ld<br/>eboot_config.cmake · pack_image.sh"]
```

## What comes out

| File | For | Contents |
|---|---|---|
| `board.yaml` | EoS | MCU, family, architecture, core, vendor, memory, peripherals |
| `boot.yaml` | eBoot | Flash layout and boot policy, with partitions calculated from the flash size |
| `build.yaml` | ebuild | A project file to start from (no targets yet, hence the warning) |
| `eos_product_config.h` | EoS | `EOS_ENABLE_*` flags for the detected peripherals |
| `eboot_flash_layout.h` | eBoot | Flash addresses and sizes as C macros |
| `eboot_memory.ld` | eBoot | Linker fragment |
| `eboot_config.cmake` | eBoot | CMake variables |
| `pack_image.sh` | eBoot | Image packing script |
| `llm_prompt.txt` | you | A prompt describing the board, for optional LLM refinement |

From the sentence above, `eos_product_config.h` contains:

```c
#define EOS_PRODUCT_NAME    "nrf52840"
#define EOS_MCU             "NRF52840"
#define EOS_CORE            "cortex-m4f"
#define EOS_FLASH_SIZE       1048576
#define EOS_RAM_SIZE         262144

#define EOS_ENABLE_BLE               1
#define EOS_ENABLE_I2C               1
#define EOS_ENABLE_SPI               1
```

Notice what it did **not** do: "I2C temperature" produced an I²C bus, not a named sensor. Read the output before you build on it.

## Inputs

| Input | Command | Notes |
|---|---|---|
| Text | `ebuild analyze "…"` or `generate-board --describe "…"` | The primary path |
| File, format auto-detected | `ebuild analyze --file design.kicad_sch` | KiCad, Eagle, BOM CSV, YAML or text |
| MCU name only | `ebuild generate-board --mcu stm32f407` | No files needed |
| KiCad schematic | `ebuild generate-board --from-kicad design.kicad_sch` | S-expression parser |
| Eagle schematic | `ebuild generate-board --from-eagle design.sch` | XML parser |
| BOM | `ebuild generate-board --from-bom parts.csv` | Component database lookup |
| Product profile | add `--product ble-sensor` | Applies a profile's defaults |

Choose the output directory with `--output-dir` (`analyze`) or `--output` (`generate-board`).

### A schematic example

The repository ships a sample KiCad schematic:

```bash
ebuild generate-board \
  --from-kicad hardware/board/sample_stm32f4_sensor.kicad_sch \
  --output config/
```

```
[info] Validation: PASS (0 errors, 3 warnings)
  WARN  [board.yaml] memory.flash: Flash size not specified or zero
  WARN  [board.yaml] memory.ram: RAM size not specified or zero
  WARN  [build.yaml] targets: No build targets defined
[ok] Board config generation complete.
```

The analyzer found an STM32F4 with a BME280 on I²C, a W25Q128 on SPI, USB, an SN65HVD230 CAN transceiver and a UART. The schematic carries no memory sizes, so the validator warns that flash and RAM are zero. `board.yaml` and `eos_product_config.h` record 0, but `boot.yaml`, `eboot_flash_layout.h` and `eboot_memory.ld` are laid out for an assumed 1 MiB of flash. Set the real sizes and regenerate before using any of them.

> [!WARNING]
> Warnings matter here. When no flash size is found, the flash layout and linker fragment silently assume 1 MiB, which may not match the part. Treat every generated file as a draft to review, not as a verified board port.

## How it decides

- A **rule engine**, not a model, does the analysis. It matches MCU names against a built-in database of 171 entries, longest name first, spanning Cortex-M parts, ESP32, RISC-V, AVR, PIC, MSP430, PowerPC, MIPS and more.
- Peripherals are detected from keywords and part numbers.
- The reported **confidence** reflects how much of the description matched.
- Generated files pass through a validator that reports errors and warnings.

### Optional LLM refinement

`ebuild analyze --llm` adds an LLM pass using a local Ollama server or an OpenAI-compatible API (`OPENAI_API_KEY`). The LLM pass runs only when you ask for it with `--llm`; otherwise the prompt is just saved to `llm_prompt.txt`.

## From analysis to a project

```bash
ebuild generate-project --text "nRF52840 BLE sensor with I2C temperature and SPI flash" --output my-sensor
ebuild generate-boot _generated/boot.yaml --output-dir _generated
ebuild pipeline --board nrf52 --skip-build
```

| Command | Does |
|---|---|
| `generate-project` | Prunes eos and eboot down to the modules the hardware needs. Clones them from GitHub unless you pass `--eos-repo` and `--eboot-repo`; `--config _generated/board.yaml` reuses an existing analysis |
| `generate-boot` | Turns a `boot.yaml` into eBoot headers, a linker script and a pack script |
| `pipeline` | Runs analysis, config generation, SDK generation and, unless skipped, the build for one board |

### Which eBoot board port is chosen

The lookup has three stages and fails closed if none matches:

1. the exact target name;
2. an MCU-prefix match, so `nrf52840` resolves to `nrf52`;
3. a core-class match against eBoot's generic boards, so `stm32f103` resolves to `cortex_m3`.

The port always matches the part's core: RP2040 maps to `cortex_m0plus`, never to a Cortex-M4F board.

## The eCAD validation gate

`HardwareGenerationGate` can wrap hardware-derived generation so that no output is written until a product's pinned eCAD contract bundle has been verified.

```python
from ebuild.eos_ai.hardware_gate import HardwareGenerationGate

result = HardwareGenerationGate().authorize_and_generate(
    verification_request,
    lambda authorization: generate_from_verified_contract(authorization),
)
```

A request pins the eCAD repository, a full 40-character commit, the contract version and digests for the schema set, receipt schema, product bundle and receipt. Branches, tags, `latest`, dirty sources, missing evidence, unavailable tools, timeouts and any non-pass on a required check all deny generation.

`ebuild receipts validate` exposes the receipt check on the command line.

> [!IMPORTANT]
> The CLI generators on this page (`analyze`, `generate-board`, `generate-project`) are **not** routed through the gate yet. Do not describe their output as contract-gated.

## The intake folder

`hardware/` is where a hardware team can drop design documents: `board/` (schematics, BOM, sample YAML boards), `soc/`, `boot/`, `software/` and `storage/`. Only `board/` contains samples today; the others are placeholders. See [`hardware/README.md`](https://github.com/embeddedos-org/ebuild/blob/master/hardware/README.md).

## Adding a board or MCU

[`docs/guides/adding_a_board.md`](https://github.com/embeddedos-org/ebuild/blob/master/docs/guides/adding_a_board.md) walks through nine steps: add the MCU to the database, map the board in the CLI, add a toolchain if needed, create the eBoot board port, register it, optionally add a hardware YAML, add the project-generator mapping, write tests, and add a QEMU test where one applies.

More detail on inputs: [`docs/ai-input-formats.md`](https://github.com/embeddedos-org/ebuild/blob/master/docs/ai-input-formats.md).
