# `ebuild quantize` — model quantization for on-device targets

Track 1 (tightly-coupled AI) build-pipeline entry point: quantize and convert
a model for an accelerator backend, with an optional bit-exactness check.
The CLI contract below is stable; backend kernels land incrementally.

## CLI contract

```
ebuild quantize --model <path.onnx|tflite> --format int8|int16
                --calibration <data/dir> --target cmsis-nn|esp-nn|aie
                [--validate] [-o <output>]
```

| Flag | Meaning |
|---|---|
| `--model` | `.onnx` or `.tflite` file (must exist). |
| `--format` | `int8` (default) or `int16`. |
| `--calibration` | Calibration data file or directory (must exist). |
| `--target` | Backend: `cmsis-nn` / `esp-nn` (tiny HAL tier) or `aie` (large tier). |
| `--validate` | Run the bit-exactness harness after conversion. |
| `-o/--output` | Output path; default `<stem>.quantized.<fmt><ext>`. |

## Targets

- `cmsis-nn`, `esp-nn` — tiny-tier backends (int8 kernels, arena SRAM; see
  `docs/track1/accelerator-hal-profiles.md` in `embeddedos-org/eos`).
- `aie` — large-tier (Versal AIE class). Accepted by the CLI but not
  implemented yet; the command points at the HAL design doc and exits 2.

## Calibration data

A directory of representative input samples (raw tensors, one file per
sample) or a single manifest file listing them. The format is intentionally
loose in the skeleton: backends define the exact sample layout when they
land. What is fixed now: the path must exist, and `--validate` compares the
quantized model's outputs against the float model's on this data.

## Honesty contract

Backend kernels are not implemented yet. Until they are, the command
validates arguments, prints the quantization plan, and exits 2 — it never
writes a fake artifact and never silently no-ops. `--validate` without a
backend exits 2 with the harness hook noted.

## Registry

Quantized artifacts are registered in `.ebuild/models.json` under the
directory you run `ebuild model` from (the current working directory; the
command does not look for `build.yaml`), with their content hash, target,
format, calibration-data hash, source path and registration time. Run
every `ebuild model` command from the same directory: from a subdirectory
they read a different, usually empty, registry. `ebuild model pin` prints
a `model@sha256:…` string for a build to pin the way it pins packages;
no build step or `build.yaml` key reads that pin or `models.json` yet.

```
ebuild model register --file mobilenet.quant.int8.tflite --target cmsis-nn \
    --format int8 --calibration data/calib/ [--name mobilenet --force]
ebuild model list                 # table of registered models
ebuild model pin --name mobilenet  # prints mobilenet@sha256:<digest>
ebuild model show --name mobilenet # full registry entry
ebuild model verify --name mobilenet [--calibration data/calib/]
```

Registration is fail-closed: a missing model file refuses the write, and an
existing name is only overwritten with `--force`. The digest is the sha256
of the artifact bytes, so re-registering after tampering yields a new
digest and the old pin no longer matches.

`verify` closes the loop: it re-hashes the artifact at the entry's recorded
source path and compares it with the stored digest, exiting non-zero on any
mismatch, on a missing artifact, or on an unknown name — so a pin is only
trusted after the bytes on disk have been shown to be the bytes that were
registered. With `--calibration`, the calibration data is re-hashed and
compared with the stored calibration hash as well.

## See also

- `embeddedos-org/eos` `docs/track1/accelerator-hal-profiles.md` — tiered
  profiles and the `eos_accel_backend_t` interface this feeds.
- `eAI` `docs/track1/runtime-api.md` — the inference-service API that
  consumes quantized models on device.
