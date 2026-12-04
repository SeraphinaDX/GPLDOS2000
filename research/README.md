# PC DOS investigation

Our goal is an original DOS-like operating system informed by documented interfaces and reproducible observations. This first pass inventories the supplied files; it does not establish a complete operating-system specification.

## Evidence and reproduction

Run from the repository root:

```sh
python3 tools/inventory.py > research/artifact-inventory.json
```

The inventory records paths, lengths, SHA-256 hashes, initial bytes, MZ header fields, possible device headers, and PKLITE marker offsets. It covers the six root runtime/configuration files and every file under `DOS/` and `images/`, excluding research and tooling. Header candidates and compression markers do not establish executed behavior. These are local inspection results, not REA Evidence records.

Current inventory: **134 files, 24,815,907 bytes**. There are 55 files beginning with an MZ header and 45 containing a PKLITE marker. The root and `DOS/` copies of `COMMAND.COM` are byte-identical. Do not assume a `.COM` extension implies an unpacked flat executable.

## Startup: what the files tell us

`CONFIG.SYS` contains, in order:

```dos
FILES=30
BUFFERS=10
DOS=HIGH
DEVICE=C:\DOS\HIMEM.SYS
DEVICE=C:\DOS\SETVER.EXE
```

This declares file and buffer limits, requests DOS high-memory placement, and names two device drivers. It does not prove these settings successfully take effect. `DOS/FILES.TXT:296` describes HIMEM as a high-memory driver; line 346 describes SETVER as a DOS-version device driver.

`AUTOEXEC.BAT` contains:

```dos
@ECHO OFF
SET PATH=C:\DOS;%PATH%
SET TEMP=C:\DOS
C:\DOS\MOUSE.COM
C:\DOS\DOSKEY.COM
```

This supplies the intended command search path, temporary directory, mouse initialization, and command-line editing setup. The literal paths require a corresponding `C:` layout in an eventual runtime experiment.

**Boot material now present:** a rescan found root-level `IBMBIO.COM` (40,726 bytes), `IBMDOS.COM` (37,066 bytes), and six `images/pcdos2000/diskNN.img` files. The earlier inventory did not contain these artifacts; its missing-kernel conclusion is superseded. `DOS/FILES.TXT:217` and `:220` describe the two COM files as PC DOS system files.

All six images are 1,474,560 bytes, with OEM bytes `IBM  7.0`, a `55AA` signature at offsets 510–511, and BPB fields describing 512-byte sectors, one sector per cluster, one reserved sector, two FATs, nine sectors per FAT, and 224 root entries. Disk 1 has root directory entries for `IBMBIO.COM`, `IBMDOS.COM`, `COMMAND.COM`, `AUTOEXEC.BAT`, `CONFIG.SYS`, and setup files. These are static observations consistent with installation media; no successful boot has yet been observed. The other five images have distribution directories and volume labels.

The current media inventory also includes eight images under `images/win311/`.
Disk 1's uncompressed `SETUP.INF` explicitly identifies Windows for Workgroups
3.11 and version `3.11.050`; it lists disks 1 through 8. This supersedes the earlier
absence of Windows media. See `research/artifact-inventory.json` for current hashes.

## First binary observations

- `COMMAND.COM` begins `E9 BD 14`: decoded as a 16-bit near relative jump, it targets file offset `0x14C0`. This is a static instruction interpretation, not a runtime trace or proof that the destination is the main command loop.
- `DOS/HIMEM.SYS` starts with `FFFFFFFF`, followed by a possible device header: attributes `0xA000`, strategy offset `0x0C49`, interrupt offset `0x0C52`, and name bytes `XMSXXXX0`. Its string at file offset `0x20FA` identifies an XMS driver version 3.15. This does not identify the kernel version.
- `DOS/SETVER.EXE` has an MZ header. Its initial CS:IP fields are `0093:0C8E`, with a 512-byte header. Translating those fields gives candidate file offset `0x17BE`; loading, relocations, and runtime behavior remain untested.
- `DOS/CHOICE.COM` and `DOS/SYS.COM` contain PKLITE notices at `0x30`. Unpacking or tracing is needed before interpreting their full instruction streams.

## Architecture questions and next experiments

| Question | Status | Next evidence |
| --- | --- | --- |
| What files and startup settings do we have? | Answered for this directory | Saved inventory and configuration |
| How does the machine reach the kernel? | Boot sector and system artifacts available | Disassemble disk 1 boot sector and trace loading |
| How does the shell load programs and call DOS? | Partial: shell artifact available | Focused 16-bit disassembly and interrupt tracing |
| How are files, memory, and devices managed? | Kernel artifacts available; behavior unresolved | Analyze IBMBIO/IBMDOS and run controlled API experiments |
| Can we run this installation? | Disk 1 boots and runs original probes on PC DOS in QEMU | Full installed-system and Windows validation remain pending |

The active acceptance target is now Windows 3.x in **386 enhanced mode**; see [COMPAT.md](COMPAT.md). The following real-mode kernel stages are foundations, not a reduction of that target. For reconstruction, use a staged design: (1) an original BIOS boot sector that prints a message, (2) a loader and minimal real-mode kernel with console input/output, (3) a small command loop, (4) program loading and selected DOS-compatible services, then (5) filesystem and memory management. These are proposed design milestones, not observed PC DOS internals. A bootable demonstration alone will not establish DOS compatibility.

QEMU is available locally. REA tools, a REA CLI, NASM, and ndisasm were not found in the initial capability check. The original PC DOS boot/kernel/COMMAND artifacts have now been executed in QEMU using a temporary disk-1 copy with original probes; source media remains unchanged. A new original boot/kernel implementation now exists under `src/` and has passed QEMU boot, COM process, memory, and keyboard tests; see the root README.

## Additional app inputs

The user added six collections under `images/apps/` after the saved core
inventory. Their bounded metadata/top-level hash manifest and later-test
checklist are in [APPS.md](APPS.md) and `app-inventory.json`. Existing demo test
markers are not GPLDOS results; none of the new apps has been run yet.
