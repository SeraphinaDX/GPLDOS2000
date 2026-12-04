# Development diagnostic floppy

The user requested notification and a pause once the first kernel/diagnostic
milestone is complete and verified. That condition is not met. Wider kernel and
utility compatibility and hard-disk system installation remain unfinished.
The completion gates in [COMPAT.md](COMPAT.md) and [FOUNDATION.md](FOUNDATION.md)
remain in force before starting the all-program second milestone.

Build with `make diagnostic-disks` or `python3 tools/builddiagnostic.py`.
The output is `build/diagnostic/diagnostic.img`, a 1.44 MB FAT12 boot floppy.
`--output PATH` selects another destination; rebuilding archives the prior package.

The disk contains original KERNEL.SYS, COMMAND.COM, FORMAT.EXE, FDISK.EXE,
FIND.EXE, FC.EXE, README.TXT and GPL licensing. Vendor programs and recovered
vendor code remain research material and are not packaged.

COMMAND /P is the primary shell and prepares argument FCBs for child programs.
FORMAT supports quick/full 1.44 MB floppy formatting, and bounded FAT16 fixed
volumes with 512-byte sectors, at most65535 sectors and56 sectors per FAT.
Fixed disks use Enter-confirmed prompts, including quick-to-full fallback on
unformatted media; cancellation returns5 without writing. Nonautomatic /V
labels use attribute28h and DOS timestamps. AUTOTEST fixed formatting omits
labels, matching the measured supplied utility. General fixed FAT12, larger
layouts, bad-sector handling, failed-write recovery, and label entry without/V
remain incomplete. FORMAT produces non-system volumes; /S and HDD boot/setup
are unfinished. See [FDISK/FORMAT](FDISK-FORMAT.md).

FDISK reports partitions and provides bounded primary/extended/new-logical
creation, active selection, and primary/logical/empty-extended/non-DOS deletion.
Logical deletion uses DOS volume-access and label queries. Existing-chain
allocation and broader layouts remain open. FIND and FC are original subsets;
the complete diagnostic utility roster and [COMMAND](COMMAND.md) remain open.

## Runtime and source validation

The runtime includes BPB/version handling, volume-access enforcement, corrected
EXEC/parser/FCB initialization and primary/logical track-coordinate translation.
All85 Makefile test commands passed without exclusions or changed frozen inputs:
`build/candidates/logical-track-v11/build/full-validation.json`. Main kernel,
COMMAND, boot and canonical image reproduce that candidate byte-for-byte;
`build/logical-track-v11-main-integration-validation.json` records promotion.
FORMAT v4 was separately validated and integrated after that kernel regression;
its source/integration evidence is `build/format-fixed-v4-source-integration.json`.

The kernel is57120 bytes within the unchanged56KiB limit. Kernel SHA256:
`72cc2f4e94e1bc5470d7ca3cceadea764d7ed5ed597c09819a523fbc5cd9be8a`.
COMMAND SHA256:
`b93c9b9ab53a0812544a8deb466c2ebe67aa823f75600dafb684fea77281dae6`.
FORMAT is20092 bytes, SHA256:
`5fb462db37a9c39149869ae49e246cb1cc8406708851e792badd62a0ad5a4754`.

The builder compiles an isolated source copy and checks runtime/shell hashes.
`research/probes/diagnostic-runtime.patch` and its JSON metadata now describe
the one-file track change against the immediately preceding FCB-v8 runtime.
An archived-base patch replay reproduces kernel, COMMAND and boot exactly:
`build/diagnostic-runtime-track-patch-replay/validation.json`. Runtime patch
replay is separate from the FORMAT source update. Previous source and media
are retained under `research/baselines/pre-logical-track-v11-integration/`.

GNU assembler/linker, GCC, make, patch, Python3 and the supplied Open Watcom
package build the media. QEMU runs the tests. The manifest records source,
compiler-package, payload and image hashes. Independent builds match exactly;
`build/diagnostic/reproducibility.json` records the replay. Diagnostic SHA256:
`f009d4500e51d634e9da34725194cb44e454d6c147e6d527564f024262fbeb78`.

## Packaged behavior

`make diagnostic-test` checks shell commands, FIND/FC and FDISK status, quick/full
formatting of disposable A5-filled B floppies, FATs/labels, file writes and fresh
readonly reboot persistence. Its report is `build/diagnostic/validation.json`.

`build/format-packaged-v4-same-session/validation.json` checks the actual packaged
runtime/FORMAT on primary quick and initially unformatted logical full formats,
under both PC DOS and GPL-DOS: free-space queries, immediate file creation,
overwrite/extension/truncation, mirrored FATs, outside-volume preservation and
fresh reboot persistence. `build/format-packaged-v4-primed-session-v2/validation.json`
adds an allocated three-cluster OLD.DAT before primary quick formatting. The
probe primes FAT/root caches, verifies OLD.DAT disappears, and verifies all three
clusters become free without reboot. This bounded cache evidence does not cover
open handles across formatting, all layouts, or injected failures.

Nine packaged FDISK deletion/label cases match native full-disk hashes and
per-key commit timing, including No, correct/wrong labels and the legacy OEM
namespace, without critical-error prompts:
`build/track-format-diagnostic-logical-deletion/validation.json`.

## Setup floppies

`make diagnostic-setup-disks` packages the runtime and disk utilities with the
original SETUP/FIND/FC. `make diagnostic-setup-test` checks invalid source/target,
cancellation, write protection, verified floppy B installation and reboot,
including installed FORMAT help and FDISK status. Results:
`build/setup-diagnostic/test-results.json`; independent-build equality:
`build/setup-diagnostic/reproducibility.json`. Setup-diagnostic SHA256:
`65aba8fdc88170853be496f8bb50684d20ec738a103295677aa19ef490c506da`.

The default setup also passes installation/reboot and independent build equality:
`build/setup-results.json` and `build/setup/reproducibility.json`. Its SHA256 is
`17639735fa707cf902cae33f9abe45037cde2ccb0303ba29fe1bd5b7197cf0ff`.
Installation remains floppy-to-floppy. Hard-disk formatting support does not
supply the still-missing hard-disk installer or system bootloader.

`build/track-format-distribution-validation.json` binds the current reports to
these media hashes. These checks establish bounded development functionality;
they do not complete the first milestone or the full PC DOS clone objective.
Earlier FCB-v8 and FORMAT-capable runtime reports remain prior-version evidence.
