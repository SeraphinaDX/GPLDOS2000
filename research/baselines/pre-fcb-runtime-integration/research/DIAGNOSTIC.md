# Development diagnostic floppy

The user requested on 2026-11-17 that work pause when the first milestone
(kernel and diagnostic boot floppy) is complete and verified. Announce that
completion and pause before starting the second, all-program milestone.
This is a conditional stopping point; the first milestone is still unfinished.

Build with `make diagnostic-disks` or `python3 tools/builddiagnostic.py`.
The output is `build/diagnostic/diagnostic.img`, a 1.44 MB FAT12 floppy.
`--output PATH` selects another destination. Rebuilding archives the previous
generated package in a sibling directory before installing the new package.
An existing destination must identify itself as diagnostic build output.

The image contains original KERNEL.SYS, COMMAND.COM, FORMAT.EXE, FDISK.EXE,
FIND.EXE, FC.EXE, README.TXT and GPL licensing. No supplied PC DOS executable is packaged.
FORMAT currently supports 1.44 MB floppy quick/full formatting and labels.
FDISK has reporting and initial primary/extended/new-logical editing subsets;
existing logical-chain editing and logical-drive deletion are unfinished.
See [FDISK and FORMAT research](FDISK-FORMAT.md) for evidence and limitations.

The builder assembles an isolated copy of the original source tree. The four
FORMAT-related source changes are now integrated into the main runtime after
all 85 regression commands passed without exclusions or changed source inputs.
`research/probes/diagnostic-runtime.patch` and `diagnostic-runtime.json` retain
the original base/candidate hashes and expected kernel hash. The builder accepts
either the integrated source or that exact previous base plus the patch; it
refuses a mismatched runtime. FORMAT-required parameter, track-format and
filesystem-geometry behavior is described in [track I/O](TRACK-IO.md).

Requirements are the existing GNU assembler/linker, GCC, make, patch, Python3
and the supplied Open Watcom compiler package. The manifest records the compiler
package hash, runtime patch, assembled runtime source hashes and all payload/image
hashes. Two independent source builds produced identical image bytes:
`f4ac2e641bd3830fd4d320173a3626a3c82918b55f242ab8ee87dd23d52adcec`.
All builds and tests use supplied compiler tooling without copying PC DOS code.

Run `make diagnostic-test` for the packaged-image check. QEMU uses a PC machine,
TCG and 16 MiB RAM, booting the diagnostic image read-only. Two disposable B:
floppies initially filled with A5 bytes receive quick/full formatting. Tests run
FDISK /STATUS against a disposable FAT16 primary, create/read CHECK.TXT through
the packaged shell, inspect FAT copies/label/data on the host, and read the saved
file in fresh boots with B: read-only. FIND searches the packaged README; FC
compares a copy written to B: before and after reboot, and host inspection also
checks that copy byte-for-byte. Both source and hard-disk bytes remain
unchanged. Results are in `build/diagnostic/validation.json`; independent build
comparison is in `build/diagnostic/reproducibility.json` when recorded.

This is a development integration artifact. The integrated kernel passed the
85-command suite and reproduces the tested runtime byte-for-byte. The diagnostic
payload and utility compatibility are incomplete. The default setup image has
also been rebuilt and passed installation/reboot checks. The first milestone and the
later all-program reverse engineering/clone milestone remain unfinished.

`make diagnostic-setup-disks` builds `build/setup-diagnostic/setup01.img` using
the diagnostic package's kernel, shell, FORMAT and FDISK, plus the original SETUP,
FIND and FC. It validates the diagnostic payload hashes before packaging.
`make diagnostic-setup-test` runs target/source rejection, cancellation, write
protection, verified installation, and reboot checks; FORMAT help and FDISK status
are executed from the installed floppy. The optional package argument leaves
the default `make setup-disks` behavior unchanged.

Equivalent direct commands are:

```
python3 tools/buildsetup.py --diagnostic-package build/diagnostic --output build/setup-diagnostic
python3 tests/setup.py --diagnostic-package build/diagnostic --setup-dir build/setup-diagnostic
```

The broad kernel test run uses an independent patched source/build tree at
`build/candidates/diagnostic-regression`, with all 85 commands from the main
Makefile test target and no exclusions. Its live/terminal report is
`build/diagnostic-full-regression.json`; log output is in the corresponding
`.log` file. The terminal report records all 85 commands passed, with unchanged
kernel/image hashes and no changed test/source inputs. Main integration evidence
is in `build/diagnostic-main-integration-validation.json`. The previous runtime
and setup artifacts remain in `research/baselines/pre-format-integration/`.
