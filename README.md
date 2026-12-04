# GPL-DOS 2000

An original GPLv3 DOS implementation in development, using the supplied PC DOS
2000 installation as a research reference. The objective includes original
replacements for all bundled PC DOS 2000 programs and setup-floppy output;
see the [bundled-program checklist](research/PROGRAMS.md). The system must build
with modern DOS-hosted tools and run Windows 3.x in **386 enhanced mode**.

**Windows does not run on this implementation yet.** The current image boots an
original real-mode kernel that loads COM programs from its FAT12 floppy, supports
nested execution, loads segmented MZ executables, reads files through DOS handles,
and manages conventional-memory blocks. Nested-directory creation on a
disposable 24 MiB FAT16 C: is tested, along with file creation/writes, truncation,
attributes, timestamps, rename/move and deletion. Sharing/locking, general volume
layouts, XMS, and
Windows cooperation remain incomplete. The supplied
Windows media identifies itself as Windows for Workgroups 3.11.

## Kernel and COMMAND boot floppy

The latest image shared for interactive testing is
[`build/candidates/batch-chain-v1/gpldos-boot.img`](build/candidates/batch-chain-v1/gpldos-boot.img).
This experimental image includes `DIR` and `COPY`. On a disposable writable
copy, `DIR` and `COPY README.TXT TEST.TXT` pass in QEMU, with the copied contents
checked against the original. Uppercase and lowercase command forms were tested;
see `build/user-dir-copy-reproduction-v1.json` and
`build/user-dir-copy-uppercase-v1.json`. The user subsequently confirmed that
automatic and interactive DIR/COPY work in 86Box with a 486 DX100 using
`build/candidates/86box-command-diagnostic-v1/gpldos-boot.img`. That image changes
only AUTOEXEC.BAT and retains the batch-chain-v1 kernel and COMMAND binaries;
see its `86box-user-validation.json`. The earlier failure's cause is unknown.

Existing images at other paths can contain older shells: the retained
`build/gpldos.img` currently lacks both commands, and the retained
`build/bootfloppy/gpldos-boot.img` lacks `COPY`. These observations are recorded in
`build/user-dir-copy-old-images-v1.json`; mount the candidate path above to try
the shared build. The retained images have not been replaced.

Run `make boot-floppy-test` to build and boot-test a dedicated 1.44 MB image at
`build/bootfloppy/gpldos-boot.img`. Its five files are the original GPL-DOS
KERNEL.SYS, COMMAND.COM, CONFIG.SYS, AUTOEXEC.BAT and README.TXT. The builder compiles an
isolated source copy and records source, tool and payload hashes in the package.

Boot it with:

```sh
qemu-system-i386 -m 16M -drive file=build/bootfloppy/gpldos-boot.img,format=raw,if=floppy,snapshot=on
```

This is a bootable development system. Kernel and shell completion remain open;
the limitations below still apply. The boot test checks permanent and secondary
shells, child execution, redirection and file persistence across a reboot.
`make command-goto-test` compares batch branching against native PC DOS output,
exit status and VGA screens, then exercises it on the GPL-DOS floppy.
`make command-if-test` checks IF conditions and complete EXEC status words against
PC DOS, then verifies batch and interactive use on GPL-DOS.

## Build and run

On a host with GNU binutils, GCC, make, Python 3, and QEMU:

```sh
make
make test
make reference-test  # optional: uses a temporary copy of supplied PC DOS disk 1
make watcom-test     # optional: supplied Watcom C tools, DOS execution/output comparison
make setup-disks     # initial Watcom-built development setup floppy
make setup-test      # install to disposable floppy B:, compare and reboot
make utility-test    # FIND and FC versus PC DOS output/status
make shell-test      # executable lookup and external-command file redirection
make command-test    # standalone COMMAND.COM on PC DOS and GPLDOS
make windows-probe   # optional: records a bounded SETUP.EXE attempt; not a pass test
qemu-system-i386 -m 16M -drive file=build/gpldos.img,format=raw,if=floppy,snapshot=on
```

The resulting image boots the original `COMMAND.COM /P` as its primary shell.
`EXIT` keeps the primary prompt running. Type `COMMAND` to launch a secondary
shell and `EXIT` to return; see [COMMAND status](research/COMMAND.md).
Type `VER` or
`HELP` at its prompt, or run `PROBE`, `PARENT`, and `MEMORY` to exercise process
and memory services. External commands without extensions try COM then EXE;
explicit paths and argument tails are supported. See [shell lookup](research/SHELL.md).
External commands also support `<`, `>` and `>>` with unquoted redirection
filenames, for example `FIND "text" < INPUT.TXT > OUTPUT.TXT`.
`FILEIO` tests file handles; `MZPROBE.EXE` tests the MZ loader.
`SYSQUERY` tests system-query and DTA behavior. `CONSOLE` tests BIOS-backed
keyboard input, flushing, and buffered line editing. `JFTTEST` exercises expanded
handle tables, inheritance, and allocation failure. `SYSVARS` checks the live
memory arena and initial DOS list-of-lists fields. `DIRQUERY` tests root searches,
file attributes, and drive queries. `MEMSTRAT` checks allocation policies;
`DSKQUERY` checks DPBs and raw block reads. Independent FCB probes now cover
open/create/close, sequential/random single-record and block access, EOF/padding, handle
exhaustion, process cleanup and reboot persistence; see [FCBIO.md](research/FCBIO.md).
FCB exact/wildcard deletion has FAT12/16 reclamation and reboot tests;
see [FCBDELETE.md](research/FCBDELETE.md). `make test` also validates persistent
directory creation, free-space counts, extended errors, and persistent file writes
on disposable media. `STATUS` displays the previous
program's exit code. Port `0xE9` mirrors console output for automated tests.

`BUILD.BAT` is the intended DOS-host build using DJGPP GCC and GNU binutils.
It produces `BUILD/GPLDOS.IMG` without Python or make. The DOS-host build has
**not been validated** here; the available native host build is tested. The
image builder is C89; the boot/kernel source explicitly selects 16-bit x86 code.
The build tools themselves may use protected mode without changing kernel mode.
The supplied Open Watcom package cross-compiles all three C build tools.
Its 16-bit fixture and executable builders run on PC DOS and GPLDOS and produce
byte-identical outputs to native GCC. The 32-bit image builder, DOS-hosted
compiler execution and a complete Watcom build remain unverified.
See [toolchain checks](research/TOOLCHAIN.md).
`make setup-disks` creates `build/setup/setup01.img` with a Watcom-built
`SETUP.EXE` that installs a verified bootable copy onto floppy B:. This initial
installer has no hard-disk installation support. See [setup media](research/SETUP.md).
The setup disk now includes an original Watcom-built `FIND.EXE` file/redirected-input
subset with PC DOS output/status comparisons; see [FIND.md](research/FIND.md).
It also includes original `FC.EXE` binary/text comparison subsets with shared
reference tests; see [FC.md](research/FC.md).
`make diagnostic-disks` builds [development diagnostic media](research/DIAGNOSTIC.md)
at `build/diagnostic/diagnostic.img`, with original COMMAND, FORMAT, FDISK, FIND, and FC
clones and the regression-tested FORMAT-capable kernel. `make diagnostic-test`
checks packaged commands, quick/full formatting, and file persistence after reboot.
`make diagnostic-setup-disks` packages that runtime and its disk utilities with
the floppy installer; `make diagnostic-setup-test` verifies installation/reboot.
The original FORMAT supports 1.44 MB floppies and bounded FAT16 fixed volumes,
including quick/full formatting, labels, and confirmed quick-to-full fallback.
General fixed FAT12, larger layouts, and failed-write recovery remain unfinished.
The FDISK prototype reports disk capacity, primary entries, and bounded
type-05 extended-partition chains. Its initial interactive path can set an active
primary partition and delete primary DOS, logical, empty extended, or non-DOS partitions
on disk 1, with label
confirmation and changes deferred until exit. Initial primary creation supports
maximum size, MiB sizes, and percentages, and includes an original MBR loader;
maximum creation on a single disk commits immediately. Extended-container creation
is tested separately against PC DOS. Initial logical-drive creation builds new
EBR chains and passes one/two-drive persistence checks. Logical deletion on
aligned existing chains is packaged with DOS label/access checks. Existing-chain
allocation, broader layouts, full compatibility, and the diagnostic payload remain unfinished.
The kernel currently reports a provisional DOS 3.30 compatibility version to
applications; its own version remains GPLDOS 0.1, with an incomplete DOS API.
`tools/image.lst` keeps image-builder arguments within DOS command-line limits.

Windows setup currently loads its INF and reaches its welcome screen with
ENTER/F3/F1 choices. Filesystem, disk, driver and XMS services remain incomplete. The harness
boots GPLDOS on A: and mounts the intact Windows disk 1 on B:, both read-only.
See [the runtime observation](research/WINDOWS.md) and `build/windows-probe.json`.
`python3 tools/winprobe.py --continue-setup` sends one ENTER at the observed
welcome screen and captures the Express/Custom selection in
`build/windows-continue.json`. `--express-setup` additionally selects Express
and captures the resulting cannot-create-directory dialog in
`build/windows-express.json`; no C: destination exists in that configuration.
Adding `--writable-destination` attaches a fresh 24 MiB FAT16 C: and records
`build/windows-destination.json` plus its disk snapshot. Setup passes the space
check and copies files. `--settle-seconds 30` reaches the Disk 2 prompt; the saved
destination contains 15 files (about 2 MB). See [rename/delete evidence](research/RENAME.md). See [the larger-disk tests](research/BIGDISK.md).
Neither XMS installation nor Windows enhanced mode has been verified.

## Layout

- `src/`: original boot and MZ loaders, kernel, FAT12/FAT16, handles, processes and MCB services.
- `tools/`: C89 FAT12/EXE builders, original test-data generator, and observation tools.
- `tests/`: QEMU tests and standalone COM probes compared with PC DOS.
- `research/`: supplied-artifact inventory, findings, and compatibility plan.
  `research/baselines/pre-v4/` preserves the earlier original implementation for historical patch replay.
- `DOS/`, root IBM binaries, and `images/`: supplied research inputs, not build dependencies.
  Added app collections are catalogued in [APPS.md](research/APPS.md) for later tests.

## Licensing and provenance

New implementation source, build scripts, tests, tools, and project documentation
are licensed under **GNU GPL version 3 only**; see [COPYING](COPYING). No IBM binary
bytes are included in the generated image. Existing supplied IBM/DOS/Windows
artifacts, including their bytes copied into Windows destination snapshots, are
excluded from this license grant and retain their existing rights.
The GPL grant does not authorize redistributing those research inputs. Keep
behavioral observations separate from original implementation decisions.

See [the compatibility plan](research/COMPAT.md) for requirements and unverified
work, and [the artifact investigation](research/README.md) for reference evidence.
