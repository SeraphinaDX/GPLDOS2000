# Development diagnostic floppy

The user requested that work pause once the first kernel/diagnostic milestone is
complete and verified. Announce completion and pause before the second,
all-program milestone. The first milestone is still incomplete.

Build with `make diagnostic-disks` or `python3 tools/builddiagnostic.py`.
The output is `build/diagnostic/diagnostic.img`, a 1.44 MB FAT12 floppy.
`--output PATH` selects another destination; rebuilding archives the prior package.

The disk contains original KERNEL.SYS, COMMAND.COM, FORMAT.EXE, FDISK.EXE,
FIND.EXE, FC.EXE, README.TXT and GPL licensing. Supplied PC DOS programs and
recovered vendor code are research material and are not packaged.

The separately assembled COMMAND /P is the primary shell. It prepares default
argument FCBs for child programs. FORMAT currently supports quick/full 1.44 MB
floppy formatting and labels. FDISK reports partitions and provides bounded
primary/extended/new-logical creation, active selection, and primary, logical,
empty-extended and non-DOS deletion. Logical deletion uses DOS volume-access
and label queries, including the legacy-OEM namespace behavior. Existing-chain
allocation, broader layouts, full utility compatibility and the diagnostic
roster remain open. See [FDISK/FORMAT](FDISK-FORMAT.md) and [COMMAND](COMMAND.md).

## Tested runtime and source build

The current runtime includes BPB geometry/version handling, volume-access
queries/enforcement, and corrected EXEC/filename-parser/FCB initialization.
All 85 Makefile test commands passed with no exclusions or changed inputs in
`build/candidates/fcb-parse-v8/build/full-validation.json`. Main was rebuilt
from source; kernel, shell, boot and canonical image match that tested candidate
byte-for-byte. Evidence: `build/fcb-main-integration-validation.json`.

The diagnostic builder compiles an isolated source copy and checks both kernel
and command hashes. `research/probes/diagnostic-runtime.patch` and its JSON
metadata track 12 changed source files, accepting the integrated source or the
exact previous base plus that patch. The archived-base patch replay also
reproduces the runtime/shell exactly; see
`build/diagnostic-runtime-fcb-patch-replay/validation.json`.
The previous source, media, builder and metadata are preserved under
`research/baselines/pre-fcb-runtime-integration/`.

The kernel is 57,044 bytes, within the unchanged 56 KiB limit.
Kernel SHA256: `14f6d54f45b8198c9786692d71965ae65c7ce8960676876daf7dc4b4c3fecef6`.
COMMAND SHA256: `b93c9b9ab53a0812544a8deb466c2ebe67aa823f75600dafb684fea77281dae6`.

Requirements are GNU assembler/linker, GCC, make, patch, Python3, QEMU for tests,
and the supplied Open Watcom compiler package. The manifest records source,
compiler-package, payload and image hashes. Independent integrated-source builds
produce identical diagnostic bytes, and the archived-base patch path reproduces
the same runtime. Diagnostic SHA256:
`140826e4941967bb045ef1dd10f173b72ecdbc6c244107af16639ab88ea8469d`.

## Packaged execution and persistence

`make diagnostic-test` runs packaged commands on disposable media. Quick/full
FORMAT initializes B: disks initially filled with A5 bytes. Tests inspect FAT copies, labels
and file contents, exercise shell writes/TYPE and FIND/FC, and verify persistence
in fresh read-only boots. FDISK /STATUS runs against a disposable FAT16 primary.
Canonical source and hard-disk bytes remain unchanged. Results:
`build/diagnostic/validation.json`; independent-build equality:
`build/diagnostic/reproducibility.json`.

Nine packaged FDISK logical-deletion/label cases also match native full-disk
hashes and per-key commit timing, including first/middle/last/sole/multiple/No,
modern correct/wrong labels and the legacy namespace. They explicitly check the
critical-error prompt is absent. Report:
`build/fcb-diagnostic-logical-deletion/validation.json`.

## Setup floppies

`make diagnostic-setup-disks` packages this runtime and its disk utilities with
original SETUP/FIND/FC. `make diagnostic-setup-test` verifies rejection of invalid
source/target, cancellation, write protection, complete verified floppy B:
installation, confirmation and reboot. Installed FORMAT help and FDISK status
are exercised. Results: `build/setup-diagnostic/test-results.json`.
Two independent setup builds match; see its `reproducibility.json`.
Setup-diagnostic SHA256:
`e0505f4827d6f88d8c0c1c547b1b2e7767232d472242a82dfe418fb582090cbf`.

The default `make setup-disks` / `make setup-test` flow is also rebuilt and passes
installation/reboot on this runtime; `build/setup-results.json` records it.
The installer remains floppy-to-floppy; hard-disk installation is unfinished.

`build/fcb-distribution-validation.json` links all current validation reports and
media hashes. Passing these checks does not complete the kernel/diagnostic
milestone. Hard-disk FORMAT and wider kernel/utility compatibility remain open.
The logical-track fix in `build/candidates/logical-track-v11/` has additional
native read/write tests but is not in this distribution pending integration.

The earlier FORMAT-capable runtime and its 85-command run remain retained under
`research/baselines/pre-format-integration/`,
`build/diagnostic-full-regression.json`, and
`build/diagnostic-main-integration-validation.json`. They are prior-version
evidence, not the current runtime's validation report.

Existing project requirements in [COMPAT.md](COMPAT.md) and
[FOUNDATION.md](FOUNDATION.md) remain in force; these distribution checks do not
replace their outstanding completion gates.
