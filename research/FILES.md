# FILES configuration and the usable System File Table

CONFIG.SYS now accepts FILES values from 8 through 255. The default without a
valid setting is 8 in the measured PC DOS runtime. Values below 8, values above
255 and trailing non-whitespace preserve the previous valid setting; they do not
clamp it. A later valid value can reduce or increase the limit. The parser uses
the existing case-insensitive, optional-equals and space/tab grammar and applies
the chosen count after closing CONFIG.SYS.

The configured value governs actual global SFT allocation and the public linked
SFT entry count. Exhaustion returns error 4 even when the per-process JFT has
space. Closing files releases slots for reuse. The maximum table has 255 slots,
indexed 00h through FEh; FFh remains the invalid JFT byte. Per-process JFT growth
is a separate service and does not create more global file descriptions.

## Standard files and process contexts

The startup JFT now maps stdin, stdout and stderr to one read/write CON file
description: the first five bytes are `01 01 01 00 02`. AUX uses entry 0 in
read/write mode and PRN uses entry 2 in write-only mode. Standard entries therefore
occupy three SFT slots rather than five. This corrects both observable sharing
and the number of free file descriptions.

A fixed system PSP at 0800h and an internal-command PSP at 0820h retain the
standard references separately. Applications inherit from the command PSP. The
original reference probe observes CON references of 9 and AUX/PRN references of
3 while its application is running; GPLDOS now produces the same references,
open modes and device information. This is still the development command loop,
not a complete COMMAND.COM or fully audited process/TSR lifecycle.

## Resident layout

The private 32-byte records and FCB owner/generation arrays now have 255 entries.
The public DOS 3.3 table lives outside the kernel code image at segment 0200h,
offset zero. Its six-byte header and 255 maximum 53-byte records occupy physical
2000h through 54D0h. The count advertised in the header is the configured FILES
value, not always 255. AH=52h exposes its actual far pointer.

This area is above BIOS/IVT memory and below the fixed root environment at
physical 7000h. System/command PSPs are at 8000h/8200h; the FAT16 cache starts at
9000h and kernel code at 10000h. The public area reuses loader scratch space only
after the kernel has taken over disk access. Import/export, open metadata,
timestamps and FCB metadata now use the public segment explicitly while retaining
private records in the kernel segment. Direct public position edits remain
supported through the existing import path.

`tests/kernelimits.py` checks the linked public-table range against the BIOS and
root-environment boundaries, as well as the existing 56 KiB kernel/stack guard.
Maximum private/public storage remains preallocated: FILES does not yet change
the conventional-memory arena's size. Per-setting memory allocation and DOS 7's
larger public/internal structures remain separate kernel work.

## Development image and build scripts

The development regression floppy now contains an original CONFIG.SYS copied
from `tools/DEVCONF.SYS`, with FILES=128. Its JFT/SFT stress workloads require that
explicit capacity; the kernel's absent/empty-configuration default remains 8.
The supplied IBM runtime CONFIG.SYS is unchanged. The host Makefile and DOS
BUILD.BAT both copy this development configuration into the image build directory.
BUILD.BAT's previously literal backslash-r/backslash-n text has also been
converted to actual ASCII CRLF lines. Host builds are tested; executing the
complete build under DOS remains an open toolchain gate.

## Reference evidence

`tests/configfiles.py` compares 18 configurations under PC DOS and GPLDOS. Before
redirection it records the JFT map, total public SFT capacity, used-entry count
and references/modes/device information for all five standard handles. It then
expands the JFT to 260 entries, opens one unchanged file repeatedly until global
exhaustion, checks error 4, reads from the highest allocated SFT slot, checks the
public position/size, closes all files and verifies reopening succeeds.

All recorded bytes match, including FILES=255 with 251 simultaneous data-file
opens after three standard descriptions and one redirected output description.
Cases cover default/minimum/maximum, invalid and duplicate settings, optional
syntax, leading zeros, line endings, cross-block comments and combined FILES,
BREAK and LASTDRIVE configuration. Data/configuration files, FAT mirrors and
source boot images remain checked. Captures and the kernel hash are in
`build/configfiles-results.json`.

Complete sharing/locking, independent FCB table semantics, installed devices,
all malformed/direct-table edits, process/TSR ownership invariants and dynamic
resident allocation remain open. The FILES and SFT evidence does not establish
completion of those broader kernel gates.
