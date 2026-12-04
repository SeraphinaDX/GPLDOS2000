# GPL-DOS 2000 setup media

`make setup-disks` produces `build/setup/setup01.img` and a SHA-256 manifest.
This initial single-floppy set contains only the original boot sector, kernel,
original `COMMAND.COM`, Open Watcom-built `SETUP.EXE`, initial `FIND.EXE` and `FC.EXE` utilities, usage notes and
GPLv3 license. Utility compatibility remains partial; see [FIND.md](FIND.md)
and [FC.md](FC.md). It excludes the
IBM/Microsoft research media and development test probes.

`MKSETUP.BAT` provides the corresponding DOS-hosted build using DJGPP GNU
AS/LD/GCC for the existing boot/kernel/image builder and Open Watcom WCL for
the installer. Set up WATCOM, INCLUDE and PATH first. It writes the same
`BUILD\SETUP\SETUP01.IMG` path using `tools/setup.lst`, without Python or make.
This batch script has not yet been executed under DOS; the validated path is
the native `make setup-disks` build and subsequent QEMU installation test.

Boot the setup floppy as A:, insert a writable 1.44 MB floppy in B:, and run
`SETUP.EXE B:`. Press Y at the overwrite confirmation. `SETUP.EXE B: /YES`
explicitly bypasses confirmation for automation. The installer copies the
entire source disk through BIOS floppy services and verifies every sector.
It commits the boot sector last. On failure the target can be partially
overwritten; the installer does not promise rollback. Remove the destination
disk and boot it as A: after success.

The installer accepts only B:, checks the BIOS drive geometry, requires A: as
the current drive and validates the source OEM/BPB/signature. Its disk calls
use BIOS drives 0 and 1 only. These checks are limited to the supported
1.44 MB floppy layout, not a general removable-disk installation interface.

## Verification

`make setup-test` builds fresh media and runs the real installer under QEMU
pc/TCG with 16 MiB RAM. A: is protected and B: is a disposable image initially
filled with A5h bytes. Tests cover A:/C: target rejection, invalid-source
rejection before writes, cancellation,
write-protection failure, automatic and interactive installation, byte-for-byte
comparison of the complete installed disk, and booting the installed result.
The test checks unchanged source media and records console output and matching
source/installed SHA-256 hashes in `build/setup-results.json`.
An independent native rebuild also produced byte-identical setup media.

## Remaining deliverable work

This is development media, not a completed PC DOS 2000 replacement release.
Hard-disk partitioning/formatting, installation onto C:, boot/system transfer,
disk-set payload selection and upgrades remain open. DOS-hosted compiler
execution and the full DOS-hosted build remain unverified. The full DOS
foundation and Windows enhanced-mode gates in `FOUNDATION.md` and `COMPAT.md`
remain required; generating a bootable setup disk does not close them.

## Primary-shell payload and isolated runtime builds

The native and DOS-hosted packaging lists now include original COMMAND.COM.
MKSETUP.BAT assembles/links it; make setup-disks depends on it. The DOS-hosted
path remains unexecuted. All batch/list/readme edits preserve ASCII/CRLF.

buildsetup.py accepts --runtime-root and --output for isolated kernel tests.
The setup test accepts matching --runtime-root, --setup-dir and --primary-shell.
V4 development media built this way passes target/source rejection, cancellation,
protected-target failure, automatic/interactive verified installation and reboot
with standalone COMMAND, FIND and FC. Complete installed images equal source
bytes. Its reports are in build/setup-v4-command. The default main-kernel
make setup-test also passes with the newly packaged COMMAND.

This does not complete partitioning, formatting, hard-disk installation, a
full diagnostic payload, or DOS-hosted toolchain verification. Runtime selection
is a build/test option, not an installer end-user flow.

The default source now uses stable v4 and starts standalone COMMAND /P.
setup-test defaults to its primary-shell expectations; --no-primary-shell
remains available for explicit archived-runtime experiments. Default installation
and reboot are being verified again after source integration.


The promoted default v4 full `make test` run has now completed successfully
(exit 0, all 85 current test commands). Exact commands and log hash are retained
in `build/v4-main-full-test-validation.json`. This verifies the current test
target; diagnostic FDISK/FORMAT and the full distribution remain unfinished.


The basic0860 getter integration is now promoted to main after all85 target
commands passed across the initial67-command run and18-command continuation.
The initial missing research-script path and make exit2 remain recorded; this
is combined completed validation, not a claim that the initial run passed.
Setup rejection/protection, verified installation and reboot passed on the same
candidate. Rebuilt main kernel/boot/COMMAND/image and setup01 image are byte-
identical to those tested artifacts, asserted in
`build/device-getter-main-validation.json`. The previous main is archived in
`research/baselines/pre-device-getter/`. Later0840/0841/0861 and external BPB/
layout candidates are not included in this promotion. Full diagnostic and
FORMAT/FDISK milestones remain unfinished.


The current default and diagnostic setup packages now use the fully tested
FCB-v8 runtime, including BPB/access/EXEC/parser changes and standalone COMMAND.
Both complete rejection/protection/cancellation/install/reboot checks pass.
Diagnostic setup also includes bounded logical deletion and tests installed
FORMAT help/FDISK status. Independent diagnostic-setup builds match exactly.
Current evidence and hashes: `build/fcb-distribution-validation.json` and
`research/DIAGNOSTIC.md`. Previous getter/v4/FORMAT integrations above are
historical stages. Hard-disk installation and milestone completion remain open.
