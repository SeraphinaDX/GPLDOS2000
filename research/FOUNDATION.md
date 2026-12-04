# DOS foundation completion plan

Windows remains the final acceptance target: complete its installer, verify
Windows 3.x in 386 enhanced mode, run Windows and DOS applications, exercise file
access, and exit cleanly. The installer is an integration test after foundation
work; it no longer determines which individual DOS service gets implemented next.

The foundation must provide a coherent DOS environment, including services that
have not yet appeared in the Windows trace. A working call dispatcher, isolated
passing probes, and correctly reported absence of optional hardware do not prove
subsystem completion. Each area needs positive, negative, cross-process and
persistence checks where applicable, using identical probes on PC DOS whenever
possible. Supplied runtime binaries remain unchanged and outside the GPL grant.

## Completion gates

The expanded active goal also requires original replacements for all bundled
PC DOS 2000 programs, including optional bundles and their supporting resources.
[PROGRAMS.md](PROGRAMS.md) and `program-catalog.json` track the supplied vendor
catalog. Each program needs behavior evidence, an implementation, DOS compiler
build validation and setup-disk inclusion. Kernel compatibility alone cannot
close this distribution requirement.

| Area | Existing evidence | Work required before the gate passes |
| --- | --- | --- |
| Boot and startup | Original boot sector and kernel boot in QEMU; initial CONFIG.SYS LASTDRIVE/BREAK/FILES reader ([CONFIG.md](CONFIG.md)), flat character DEVICE INIT and handle routing ([DEVICE.md](DEVICE.md)) | Supported disk layouts, boot-drive handling, remaining startup configuration, full driver support and reproducible recovery paths |
| Command environment | Development command loop; COM/EXE lookup, argument tails and external-command input/output/append redirection have PC DOS probes; see [SHELL.md](SHELL.md) | Complete DOS parsing, PATH search, environment commands, batch files, full redirection, pipes, errorlevels, essential file/directory commands and console behavior |
| Process lifecycle | COM/MZ, /HIGH, relocations, PSP/environment, nested EXEC and reclamation probes | Complete EXEC modes, termination callbacks, resident lifecycle, control-break behavior, malformed inputs and process-state invariants |
| Conventional memory | MCB allocation, resizing, coalescing and policies have probes | Arena corruption handling, ownership edge cases, full process/TSR interactions and DOS-visible internal consistency |
| DOS internal state | List of lists, DPBs/CDS, InDOS and live SFT/JFT coherence and configured 8..255 capacity probes ([FILES.md](FILES.md)) | Complete device/buffer/FCB structures, SDA, sharing and relevant multiplex protocols; extend direct-access validation |
| Files and directories | FAT12/16 reads/writes, seeks, aliases, nested paths, searches, timestamps, rename/delete, directory growth/removal/rename, writable floppies, protected-media failures, B: hot-swap/stale-handle recovery, block-driver Media Check/Build BPB, initial primary/logical FAT12/16 discovery and multiple-volume selection ([PARTITIONS.md](PARTITIONS.md)) and reboot probes | Broader geometries, general partition semantics and cross-disk drive ordering, complete media/critical-error semantics, sharing/locking, complete error paths and mutation consistency |
| Legacy FCB services | Filename parsing, open/create/close, sequential/random single-record and block I/O, EOF/padding, JFT exhaustion, process reclamation and reboot probes; exact/wildcard deletion has FAT12/16 probes; see [FCBIO.md](FCBIO.md) and [FCBDELETE.md](FCBDELETE.md) | Complete search semantics (initial probes in [FCBSEARCH.md](FCBSEARCH.md)), complete rename semantics ([FCBRENAME.md](FCBRENAME.md)), complete deletion/error/device and copied/inherited FCB semantics |
| Console and devices | BIOS console subset, redirected byte input and AH=02h/06h/09h output ([CONSOLE.md](CONSOLE.md)), NUL and some IOCTL/device headers | Cooked and redirected input, Ctrl-C/Break, standard devices, request packets, complete supported IOCTLs, device chain and installable drivers |
| System services | Version, drives, break flag, DTA, basic extended errors plus measured character-driver metadata ([EXTENDED-DRIVER-ERRORS.md](EXTENDED-DRIVER-ERRORS.md)), initial custom INT24 callbacks for installed-device readiness, read/write and open/close errors, with public critical/InDOS state ([DRIVER-IO-ERRORS.md](DRIVER-IO-ERRORS.md)) | Date/time, country/code page, remaining DOS 3.x calls, critical errors and documented unsupported/optional-service behavior |
| Extended memory | Vendor helper can participate in disposable Windows experiments | Original XMS/A20/HMA implementation and lifecycle tests; optional memory facilities need accurate discovery and independent tests |
| DOS-hosted build | Native GNU build and BUILD.BAT exist | Execute the DOS toolchain build, resolve tool/format differences and verify reproducible boot media |
| Broad DOS workloads | Added applications catalogued | Run a documented suite of ordinary DOS applications and utilities; diagnose failures by subsystem and add non-installer regression coverage |
| Windows integration | Reference PC DOS reaches graphical Setup; GPLDOS has passed the former extender fault | After the gates above, complete all installation stages on GPLDOS, then validate enhanced mode, applications, file access and clean exit |

None of these broad gates is currently declared complete. Existing probes remain
valuable regression evidence for their exact assertions. A service listed as
implemented can still be incomplete in flags, errors, edge cases or interactions.

## Execution order

The user's current priority is to finish the cloned kernel before implementing
the bundled applications. Keep the existing FIND, FC and setup prototypes as
regression workloads; defer expanding their functionality and adding further
bundled replacements until the kernel gates pass. The catalog remains the
distribution scope after that milestone. A booting kernel or a passing utility
suite alone does not satisfy the kernel milestone.

For this milestone, prioritize boot, process and memory lifecycle, filesystem
and FCB services, devices and console, DOS internal structures, system services
and extended memory. Command-environment work should address dependencies needed
to exercise those services; full shell and bundled-application completion follows
the kernel. Record each remaining limitation rather than declaring the kernel
complete from the currently covered calls.

1. Audit public DOS services and internal structures; retain an explicit missing
   list. [SERVICES.md](SERVICES.md) and `tools/serviceaudit.py` now inventory
   INT 21h routing and identify missing work; subfunction/internal-state audits
   remain open. Correct SFT/JFT coherence as part of a complete handle/device subsystem.
2. Complete file/directory operations, legacy FCB APIs, disk/media semantics,
   sharing, error handling and persistence validation as a subsystem.
3. Complete process, memory, device and console behavior, including lifecycle
   interactions and optional-service discovery.
4. Complete system/date/time/localization and startup/command environment.
5. Implement original extended-memory services and validate the DOS-hosted build.
6. Exercise the broader DOS application suite and close remaining foundation
   defects, then resume full Windows installation and enhanced-mode acceptance.

Tests can expose dependencies that change the detailed order. Such changes must
preserve all completion gates, rather than replacing them with the next installer
milestone. Installer probes may still be used for diagnosis, but an installer
screen is not a substitute for a completed DOS subsystem.
