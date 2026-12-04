# Repository Guidelines

## Project Structure & Module Organization

This repository contains PC DOS 2000 runtime artifacts and startup configuration. The project goal is to understand how this operating system works and use those findings to build an original implementation.

- `AUTOEXEC.BAT` configures the command environment and starts mouse support and DOSKEY.
- `CONFIG.SYS` configures buffers, file limits, and memory and compatibility drivers.
- `COMMAND.COM` is the command interpreter; `WINA20.386` is a supporting runtime artifact.
- `DOS/` contains executables, drivers, help files, and vendor documentation. Start with `DOS/README.TXT` and `DOS/FILES.TXT`.
- `DOS/SYSTEM/` contains supporting overlays and help resources; `DOS/DATA/` contains RAMBoost and RAMSetup configuration.

No implementation source tree, build system, or automated test suite is currently present. Keep future implementation code, research notes, and tests clearly separated from the supplied runtime artifacts.

## Development & Validation Commands

There is no repository build or local launch command. Use a separately configured DOS-compatible virtual machine or emulator for runtime investigation.

- `file AUTOEXEC.BAT CONFIG.SYS COMMAND.COM` checks file types and text encodings on the host.
- `sha256sum COMMAND.COM DOS/HIMEM.SYS` records hashes before investigating binaries.
- Inside DOS, run `VER` to identify the runtime, `MEM` to inspect memory, and `HELP` to explore commands.

Record the emulator configuration, disk layout, commands, and observed results for reproducible experiments.

## Editing & Naming Conventions

Preserve existing uppercase DOS filenames, 8.3 naming patterns, ASCII encoding, and CRLF line endings in DOS configuration files. Keep batch commands left-aligned and use existing uppercase command style. No formatter or linter is configured. Avoid modifying supplied binaries during analysis.

## Testing & Research Guidelines

Always try to decompile the relevant supplied component before implementing or
extending its clone. Inspect existing saved decompilation first; retain new
pseudocode, disassembly, artifact hashes, tool versions and limitations in the
research/build analysis directories. If decompilation fails, record the actual
failure and continue investigation from supported evidence. Recovered vendor
code remains research material; implementation source must be original.

The compatibility target is behavior indistinguishable from PC DOS 2000,
including output, exit codes, prompts, disk mutations, and error recovery.
When working on a tool or program, pursue whole-program decompilation before
extending its clone. Inventory all recovered functions, indirect targets,
packing/overlay layers, unresolved regions, and decompiler failures. Targeted
routine exports or a successful batch export do not establish full recovery.
Keep this investigation open until its coverage and limitations are verified;
do not substitute passing subset tests for the requested compatibility scope.

Validate startup changes in a disposable disk image. Check command execution, configured paths, driver loading, and memory behavior. Distinguish observed behavior from hypotheses; cite filenames and offsets for binary findings. Future implementation tests should exercise documented DOS behavior. No coverage threshold exists.

## Commit & Pull Request Guidelines

Git history is unavailable in this checkout, so no established commit convention can be verified. Use concise, imperative subjects such as `Document startup driver order`. Describe the affected subsystem, evidence, validation environment, and compatibility implications. Link related issues when available and include console output for behavioral changes.
