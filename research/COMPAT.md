# DOS and Windows 386 compatibility plan

## Required outcome

The current milestone order is kernel reverse engineering and an original
diagnostic boot floppy first, followed by reverse engineering and original
replacements for the included programs. The distribution deliverable is a build
script that generates setup floppies. Existing Windows and DOS-hosted build
requirements remain tracked below; they do not move bundled-program work ahead
of the kernel/diagnostic disk milestone. A bootable development image alone does
not establish completion of the diagnostic disk. The diagnostic floppy must
include an original, separately built COMMAND.COM clone; the kernel's embedded
development command loop does not satisfy that requirement. Acceptance needs
startup loading of that interpreter and on-floppy command/process/diagnostic
execution tests. COMMAND.COM is part of milestone one, ahead of the other
bundled-program replacements.

The diagnostic floppy also requires original clones of PC DOS utilities used
for diagnosis; a collection of API test probes alone does not satisfy it.
Those utility clones belong to milestone one alongside COMMAND.COM. Complete
reverse engineering/replacement of the remaining bundled collection is milestone
two. The exact first-disk utility roster and capacity still need to be defined
and verified; no utility is complete merely because a limited subset exists.
FDISK and FORMAT are explicitly required on that diagnostic floppy. Their
original clones must support actual partitioning/formatting, with disposable
disk-image verification; a menu, informational stub or host-only image builder
does not satisfy either utility requirement.

The expanded distribution goal includes original replacements for every
program bundled with PC DOS 2000, modern DOS open source compiler builds and
a build script producing setup floppy disks. [PROGRAMS.md](PROGRAMS.md)
tracks the vendor catalog, including optional bundles and supporting files.
No bundled-program replacement is currently declared complete.

Build an original GPLv3 DOS implementation with modern DOS-hosted tools and run
Windows 3.x in **386 enhanced mode**. The user's correction from real mode to
386 mode supersedes the earlier real-mode Windows proposal. The DOS kernel
starts in real mode; Windows supplies its protected-mode/V86 environment.
Neither a real-mode-only Windows demonstration nor a boot banner satisfies this goal.

The supplied `images/win311/Disk01.img` contains `SETUP.INF` identifying Windows
for Workgroups 3.11, version `3.11.050`; use this as the concrete initial target.
Record machine configuration, drivers, startup options, and results. Other Windows
3.x versions need separate verification. Do not substitute a mode-detection stub
for a genuine Windows run.

## Acceptance evidence

| Requirement | Evidence needed | Current state |
| --- | --- | --- |
| GPLv3 original implementation | License text, scoped grant, source and build provenance | Initial original code and GPL-3.0-only grant present; IBM inputs excluded |
| Build with modern MS-DOS tools | Successful `BUILD.BAT` on DOS with recorded DJGPP tool versions | Script provided; only native GNU toolchain build tested |
| Boot and read filesystem | Boot original image, exercise fragmented FAT12 chains | Boot and kernel read fragmented FAT12 root files; initial DOS handle API tested |
| DOS process environment | COM/MZ loading, PSP/environment, termination, nested EXEC tests | COM and segmented MZ/relocations, PSP/environment/tail/FCBs, four nested contexts, termination/status tested |
| DOS filesystem services | Handles, searches, paths, directories, devices, error semantics; persistence tests | Initial read-only root-file handles, seek/dup/inheritance and console/NUL output, root searches/attributes and drive queries tested; nested directory creation/persistence on test C: verified; 24 MiB FAT16 destination and file writes/truncation/rename/delete tested; sharing/recovery pending |
| DOS memory/services | MCB allocation, interrupt vectors, BIOS integration, disk APIs, internal state needed by Windows | BIOS-sized arena, child environment MCBs, allocation/free/resize/coalescing, vectors, DPB queries and conventional allocation policies tested; Windows internals pending |
| Extended memory | XMS services, A20 ownership, HMA policy, allocation/move tests | Not implemented |
| Windows cooperation | Validate startup/exit multiplex protocols and DOS state across mode changes | Not implemented |
| Windows 3.x enhanced-mode run | Verified enhanced mode; launch Windows and DOS applications, access files, exit back to DOS | SETUP loads INF and reaches its welcome screen; required driver services and enhanced mode unverified |
| Reproducibility | Saved build versions, media hashes, machine settings, test commands and logs | Artifact hashes plus QEMU console/program hashes saved in build test records |

## Foundation-first execution policy

The user's revised direction is to flesh out the DOS environment before using
Windows installation as the next development driver. [FOUNDATION.md](FOUNDATION.md)
contains the subsystem completion gates and current execution order. These gates
supersede the incremental ordering below; the historical implementation notes
remain evidence for their tested subsets. Windows remains the final outcome.

## Historical implementation order

1. Establish original boot/kernel code and reproducible image tests. **Initial
   implementation exists:** FAT12 boot, console INT 21h functions 02h/09h, keyboard
   command loop. This is a foundation, not a DOS-compatible kernel.
2. Add a shared filesystem layer and COM execution with PSP, environment, return
   handling, interrupt-vector services, and conventional memory accounting.
   **Initial implementation tested against PC DOS:** COM EXEC, PSP, environment,
   command tail and FCB copying, status, vector restoration, and MCB operations.
3. Complete filesystem I/O, directory/search APIs,
   devices, error reporting, and compatible process/memory state. Use independent
   executable probes to compare reference and original systems. **Now tested on
   both:** segmented MZ loading/relocation and initial file handles including
   32-bit positions, duplicates and inheritance. Root/nested searches and directory lifecycle now have shared probes; file writes/truncation now have shared probes; sharing/locking and general volume
   layouts remain pending.
4. Implement and test XMS/A20 and relevant DOS/Windows cooperation. Discover the
   precise dependencies by tracing the reference and actual Windows startup;
   do not report Windows as installed before Windows takes ownership.
5. Boot supplied Windows installations on the new DOS, investigate failures,
   and validate enhanced-mode operation, applications, file access, and exit.
6. Build and test using the DOS-hosted toolchain. Record any DJGPP COFF/linker
   differences, repair portability issues, and compare generated media.

## Documentation sources

Microsoft's *Windows 3.1 Device Drivers* documents the Windows initialization and
termination broadcasts, including INT 2Fh/AX=1605h and 1606h. Drivers can supply
startup information or release extended memory in response. This establishes a
protocol to investigate, not proof that implementing two calls suffices:
[About the Services and Notifications](https://dos-help.soulsphere.org/ddag31qh.hlp/winint2fabout.html),
[Initialization Notification](https://dos-help.soulsphere.org/ddag31qh.hlp/Interrupt_2Fh_Function_1605h.html).

Microsoft's [Windows 3.1 Resource Kit](https://www.bitsavers.org/pdf/microsoft/resource_kits/0030-31645_Windows_3.1_Resource_Kit_199202.pdf)
describes enhanced-mode requirements and memory configuration. The implementation
must be verified against actual target behavior; listed dependencies above are
work areas, not a claim to have recovered the complete compatibility contract.

## Current verification

`make test` exercises fragmented FAT12 loading, BIOS keyboard commands, COM/MZ
startup and nested EXEC, PSP/environment/tail/FCBs, interrupt handlers, exit status,
INT 20h return, memory allocation/free/resize/coalescing, invalid segments, and
reclamation of leaked child allocations. It also rejects missing kernels and
broken boot FAT chains. It also tests >64 KB file reads, 32-bit seeks, handle
inheritance/duplication/reclamation, NUL and console writes, large segmented MZ
loads, cross-sector relocation records, negative segment aliases, and failed-load
rollback for malformed executables. Two-drive tests use different FATs/content,
switch the default drive, and recover A: reads after failed B: selection. Initial
DTA, root-directory, drive and break-flag services have shared reference probes.
QEMU runs with TCG, 16 MB RAM, and read-only media.

`make reference-test` runs the exact same original process, memory, file-handle, MZ and system-query probe binaries
on a temporary copy of `images/pcdos2000/disk01.img`, with a replacement AUTOEXEC
that runs them. Unused setup files are emptied in that temporary copy to make
room for original large test fixtures. The original source image is checked unchanged. Results include
program SHA-256 hashes and captured port-E9 markers in
`build/reference-results.json`; the original-kernel console and image hash are
recorded in `build/boot-results.json`. The native build and both suites pass.
This proves the tested service subset, not general DOS or Windows compatibility.

Current limits: four nested process contexts; 1.44 MB FAT12 volumes plus a 24 MiB
FAT16 destination; A:/B: support writes when the BIOS/backend permits; initially 20 JFT entries per process,
growable with AH=67h; 128 SFT entries total. Initial
open/read/close/seek/dup/forced-dup services, console writes, NUL and IOCTL device
classification exist. Sharing/locking, general writable media, crash recovery, and
cooked console reads are not established. Buffer reads may not cross a 64 KB
segment boundary. COM files are limited to 65,024 bytes. MZ checksums, overlays,
load-only/overlay EXEC subfunctions, and the complete set of executable variants
remain unverified.

EXEC now chooses the largest available block permitted by an MZ header; COM gets
remaining available memory, with a stack capped at 64 KB. The MCB arena covers
segment 2000h through the BIOS-reported conventional-memory limit (capped below
A000h); child environments are separate MCB allocations owned by their PSPs.
The root shell environment remains reserved below the kernel. AH=00h/4Ch and INT 20h resume parents;
user-defined INT 22h callbacks and Ctrl-C/critical-error behavior remain pending.
Memory corruption handling, full DOS internal structures, XMS/A20 and the
DOS-hosted build still require work.

The Windows observation tool boots original GPLDOS on A: and the intact supplied
Windows disk 1 on B:. Setup loads its INF and reaches its welcome screen with
ENTER/F3/F1 choices. AH=52h now provides a partial list of lists pointing to the
live MCB arena, per-drive CDS records and a NUL device header. The shared
`SYSVARS.COM` probe passes on PC DOS and GPLDOS. Disk tables and full DOS internal
structures remain incomplete; see [SYSVARS.md](SYSVARS.md).
DPB and conventional memory-strategy probes now pass on both systems; no-UMB
and no-redirector responses are explicit. See [DISKINFO.md](DISKINFO.md). Initial
root searches, attributes, root-directory changes and drive queries pass shared PC DOS probes; see [SEARCH.md](SEARCH.md). A separate bounded
run sends ENTER at the welcome screen and reaches Express/Custom selection.
Selecting Express in a further bounded capture reaches a cannot-create-directory
dialog in the no-C: configuration. AH=39h/59h and a disposable test C: now
have shared directory probes. C: has since grown to 24 MiB FAT16: Setup passes
the space check, copies 15 files, and reaches the Disk 2 prompt. See [BIGDISK.md](BIGDISK.md).
`build/windows-probe.json` and `build/windows-express.json` record console, VGA
text, registers, hashes and failed calls. This is neither an installation pass nor an
enhanced-mode run. See [WINDOWS.md](WINDOWS.md) and [SYSTEM.md](SYSTEM.md).

The process probes use documented layouts and interfaces from Microsoft's
[MS-DOS Encyclopedia, PSP appendix](https://www.pcjs.org/documents/books/mspl13/msdos/encyclopedia/appendix-h/)
and [system-call reference](https://www.pcjs.org/documents/books/mspl13/msdos/encyclopedia/section5/).
They are standalone executables, without imports of kernel implementation symbols.

Initial C: file creation/writes, truncation, attributes, timestamps and partial
full-disk writes now have shared PC DOS probes and independent persistence
checks. See [FILEWRITE.md](FILEWRITE.md) for coverage and current limits.

Closed-file rename/move and deletion now pass the shared PC DOS oracle and
independent native persistence tests; see [RENAME.md](RENAME.md). The added apps
are catalogued in [APPS.md](APPS.md) and have not been run on GPLDOS.

The DOS-format SFT now has independent PC DOS coherence/capacity/device probes;
see [SFT.md](SFT.md). This covers specific handle and internal-state contracts,
not completion of the handle/device or DOS foundation gates.

Subdirectory chain growth and empty-directory removal now have shared PC DOS
probes plus independent FAT12/16 reboot, reclamation and disk-full checks; see
[DIRGROW.md](DIRGROW.md). Other filesystem foundation gates remain open.

Same-parent directory renaming now has independent metadata/identity, CWD,
open-descendant and PC DOS probes; directory moves through AH=56h are rejected
as specified by Microsoft. See [DIRRENAME.md](DIRRENAME.md).

Initial FCB open/create/close and sequential/random single-record operations now
have shared PC DOS probes, process reclamation and read-only reboot checks.
Initial block I/O probes also pass. Exact/wildcard deletion now has FAT12/16,
attribute and reboot probes; see [FCBDELETE.md](FCBDELETE.md). Searches, rename
and full legacy FCB semantics remain open; see [FCBIO.md](FCBIO.md).

## User clarification: exact behavior and full tool decompilation

The target is behavior indistinguishable from PC DOS2000, including observable
output, exit codes, prompts, disk mutations and failure/recovery behavior.
Subset tests do not replace that target. When working on a tool/program, pursue
whole-program decompilation before further clone extension, retaining unresolved
functions, code/data boundaries, packing/overlay layers and tool limitations.
The current FORMAT whole-program effort and remaining audit are documented in
[FORMAT-DECOMPILATION.md](FORMAT-DECOMPILATION.md).
