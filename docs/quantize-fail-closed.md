# `ebuild quantize`: fail-closed design invariant

**Status:** design invariant (2026-10-07). This document records a property
the `ebuild quantize` step MUST have; it constrains the implementation, it is
not the implementation. A command skeleton has since shipped; see
[Current state](#current-state) for where it meets this document and where it
does not yet.

## The invariant

`ebuild quantize` MUST **fail closed** when calibration data is absent:

- Exit non-zero.
- Emit nothing — no output model file, no stub, no placeholder.
- Never write a placeholder or garbage model and call it quantized.

A quantize step that "succeeds" by writing zeros has corrupted the build
artifact silently. That failure mode must be unreachable, not merely unlikely.

## Post-step validation contract

Before the step completes, it MUST validate the quantized output (the exact
mechanism is an implementation detail; the contract is not):

1. **Hash-compare** the output against the source checkpoint, OR
2. **Accuracy smoke-test** the output on a calibration sample,

and refuse to emit the output if the check fails. In particular: if the
output weights are all-zeros or placeholder-shaped, delete the partial
output and exit non-zero — the build must fail loudly at the quantize step,
not silently at deploy time.

## Defect-class evidence

This invariant exists because the failure class is real, in this org, this
week: eNI#40 — `tools/quantize_model.py` writes a **zero-weight
placeholder**, ignores its input, and exits 0. That incident is exactly what
this invariant prevents: input is ignored → output is placeholder → build
"passes". If `ebuild quantize` ships without this invariant, it will
reproduce that bug as a feature.

## API shape (future, when implemented)

- `ebuild quantize --validate=<hash|smoke>`: select the validation contract.
- Validation is **always on by default**.
- `--no-validate` is an **error, not a flag**. There is no supported way to
  turn validation off; a user who wants to skip it is asking for a different
  tool.

## Current state

The shipped `ebuild quantize` (`ebuild/cli/commands.py`) is a skeleton:

- **Fail closed: met.** The command never writes a model. With any valid
  arguments it prints the plan, warns "Backend kernels not yet implemented;
  nothing was written." and exits 2. A model that is not `.onnx` or
  `.tflite`, or `--target aie`, also exits 2. `--calibration` is a required
  option and must name an existing path, so a run without it is rejected
  before anything else happens.
- **API shape: not met yet.** Validation is a boolean
  `--validate/--no-validate` that defaults to **off**. `--no-validate` is
  accepted, not an error, and there is no `--validate=<hash|smoke>` selector.
  These must change before a backend that writes output is added; until then
  no output exists to validate.

User-facing usage is in [quantize.md](quantize.md).
