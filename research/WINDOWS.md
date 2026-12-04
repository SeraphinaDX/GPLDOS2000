# Windows for Workgroups 3.11: runtime investigation

`make windows-probe` boots original GPLDOS on A: and mounts an unchanged copy of
`images/win311/Disk01.img` on B:. It selects B: and runs `SETUP.EXE`. Both media
are read-only, with no hard disk. Temporary media is removed afterward, and both
source images are checked unchanged. No vendor bytes enter the distributable
GPLDOS image.

## Progression from observed failures

1. The 244,255-byte MZ executable, with 4,550 relocations and an 18,432-byte header,
   first reached AX=3000h and exited. AH=30h now reports a provisional DOS 3.30
   compatibility version; this does not certify a complete DOS 3.30 interface.
2. The executable-only harness reached S001 (missing SETUP.INF). Drive queries
   and root-directory queries were also missing. The harness now provides the
   complete first Windows disk on B:, rather than an incomplete file selection.
3. Setup then reached S002 (cannot load SETUP.INF). Failed-call traces recorded
   allocation errors (AH=48h, error 8). The original arena was artificially capped
   at 320 KB. It now extends to the BIOS conventional-memory limit, with child
   environments allocated and reclaimed through MCBs. The captured BIOS limit is
   639 KB; low kernel/reserved memory remains outside the arena.
4. Setup loads the INF and displays “Installing XMS memory manager…”. Console
   input and handle-table growth now have shared PC DOS probes. AH=31h has an
   initial resident-return implementation but lacks a dedicated reference probe.
5. AH=52h now exposes the live MCB arena, root-only CDS records and a NUL header.
   Setup reaches the **welcome screen with ENTER/F3/F1 choices**. No AH=52h
   unsupported marker appears. See [SYSVARS.md](SYSVARS.md) for binary offsets,
   structure limits and the shared reference probe.
6. Root-directory changes, file-attribute queries, removable/local-drive queries
   and root file searches now have shared PC DOS probes. The latest capture no
   longer reports those calls as unsupported. The then-remaining unsupported
   calls were AH=5Fh (redirector), AH=58h (memory strategy/UMB), and AH=32h (DPB).
   `python3 tools/winprobe.py --continue-setup` observes the welcome screen,
   sends ENTER, and captures **Express/Custom Setup selection** in
   `build/windows-continue.json`. This additional step uses read-only media and
   does not perform an installation. See [SEARCH.md](SEARCH.md). Later calls
   observed after failures may still be affected by earlier failures.
7. DPB queries and conventional allocation policies now pass shared PC DOS probes.
   No-UMB and no-network responses are explicit. The welcome capture has no
   unsupported-call markers. `python3 tools/winprobe.py --express-setup` observes
   both previous screens, selects Express, and captures a **cannot-create-directory
   dialog** in `build/windows-express.json`. There is no C: destination. The new
   trace identified missing AH=39h (create directory) and AH=59h (extended error).
   This is an observed error path, not installation progress. See
   [DISKINFO.md](DISKINFO.md) for interfaces, tests and limits.

8. A disposable 1.44 MB FAT12 C:, persistent nested directory creation, free-space
   counts and extended errors now have original/shared probes. With
   `--express-setup --writable-destination`, Setup reaches an **insufficient-space
   dialog requiring 14,000,000 bytes**. The harness preserves A:/B: and saves
   `build/windows-destination.json` and the destination snapshot. No installation
   has succeeded. See [WRITE.md](WRITE.md) for scope and reproducible checks.

9. The destination now has 24 MiB and uses FAT16. Native tests cover its real
   geometry, fragmented file reads, directory writes and reboot persistence.
   Setup passes the space check and reaches **Copying: COMMDLG.DLL**, then shows
   a dialog claiming a read-only target file. The saved disk contains WINDOWS
   and SYSTEM directories but no such file. This message does not establish a
   pre-existing read-only file. The trace records unsupported AX=3C00h (create
   file); ordinary file creation/writes are unimplemented.
   See [BIGDISK.md](BIGDISK.md) and the bounded trace for remaining failures.

10. C: file creation/writes, truncation, attributes and timestamps now pass
    original shared PC DOS probes. A longer bounded run saves a 97,936-byte MZ
    temporary file as WINDOWS/SYSTEM/TEMP.000. The trace next reports unsupported
    AH=56h (rename) and AH=41h (cleanup deletion), followed by the same COMMDLG.DLL
    dialog. No COMMDLG.DLL has been installed. See [FILEWRITE.md](FILEWRITE.md)
    for persistence, full-disk behavior, file hash and compatibility limits.

11. AH=56h rename/move and AH=41h deletion now pass shared PC DOS probes, with
    independent native FAT/data/persistence checks. The ten-second bounded run
    reaches **27%, copying WFWSETUP.DLL**, and those two unsupported markers are
    gone. A thirty-second run reaches the **Disk 2 prompt**. The saved destination
    contains 15 regular files totaling 2,093,261 bytes, with matching FAT copies.
    Installation and enhanced mode remain unverified. See [RENAME.md](RENAME.md).

Neither XMS installation nor Windows protected/enhanced-mode operation has been
verified. The destination is an unpartitioned 24 MiB FAT16 volume. Complete keyboard
semantics, resident-program lifecycle, DOS internals, XMS/A20, directory growth,
general disk layouts and subsequent Windows startup requirements remain unfinished.

## Evidence and reproduction

Run `make windows-probe` after building. `build/windows-probe.json` contains source,
executable, kernel and boot-image hashes; QEMU version/configuration/status;
observation stop reason; BIOS conventional-memory size; unsupported/failed DOS
calls; port-E9 output; text-video memory; and CPU registers. Diagnostics are
bounded and are not a complete interrupt trace. The capture is a local QEMU
observation, not a REA Evidence record or a Windows acceptance-test pass.
`make clean` removes it; rerun the command to regenerate it.

Final acceptance still requires actual 386 enhanced-mode startup, Windows and
DOS applications, file access, clean exit, and a verified DOS-hosted build.


12. The `--follow-media` probe now supplies the requested Disk 2 through QMP,
    using disposable read-only copies and verifying source hashes. DOS disk reset
    invalidates the FAT and directory-sector caches. Setup copies its initial
    Windows runtime and attempts to start Windows, but returns with “Cannot find
    files needed to run Windows in standard mode.” This is not installation
    completion. AH=29h FCB filename parsing and AH=50h PSP switching remove their
    unsupported-call markers; the message persists. `tests/fcbs.py` runs the same
    original probe under GPLDOS and PC DOS: wildcard expansion, retained empty
    components, returned SI/DI, and PSP switching pass on both. FCB file I/O is
    still unsupported. Parsing options follow [RBIL AH=29h](https://fd.lod.bz/rbil/interrup/dos_kernel/2129.html);
    PSP semantics follow [RBIL AH=50h](https://delorie.com/djgpp/doc/rbinter/id/92/29.html).

    A subsequent bounded filename trace identifies the transition precisely:
    DOS Setup executes `C:\WINDOWS\system\dosx.exe`, which opens
    `C:\WINDOWS\SYSTEM.INI`, probes absent memory-manager devices, and reports
    six failed AH=43h queries before returning with the standard-mode message.
    The actual failed attribute-query paths still need tracing. No Disk 3 request
    or graphical installation completion has been observed.

13. The executed program's environment trailer now preserves its full canonical
    pathname. An identical subdirectory EXEC probe passes on native C: and PC DOS
    A:. DOSX subsequently finds and executes
    `C:\WINDOWS\SYSTEM\KRNL386.EXE`, then reports a DOS extender fault after
    querying the unsupported InDOS pointer. This replaces the earlier missing
    kernel message. AH=34h and actual busy-state tracking now pass a shared PC DOS
    probe; the next installer run will establish their effect. No completion is
    claimed. See [PROCESS.md](PROCESS.md) and [SYSTEM.md](SYSTEM.md).

14. AH=34h removes both InDOS unsupported markers but does not eliminate the
    extender fault. QEMU's exception trace now proves execution entered protected
    mode: #GP at CPL 3, CS=0053h, IP=2B9Ah, linear address 001134BAh, A20 enabled,
    CR0=00000011h. This is a fault observation, not successful graphical setup or
    enhanced-mode acceptance. The diagnostic AX=DC44h call reaches DOS through a
    DOSX real-mode transition frame (2678:0257 in this run), so it must not be
    treated as an independently documented DOS API merely from its number.
    `--trace-interrupts` saves QEMU exceptions; the harness additionally captures
    physical RAM and a PPM screen for examining subsequent failures.
