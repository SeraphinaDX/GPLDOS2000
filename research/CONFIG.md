# Initial CONFIG.SYS reader: LASTDRIVE and BREAK

GPLDOS now reads CONFIG.SYS from the root of its boot volume after disk discovery
and before the calendar/banner/command loop. It streams ordinary read-only file
I/O in 256-byte blocks, closing the handle afterward. Missing or empty files
retain the default drive capacity E: (five letters). The initial implemented directives are LASTDRIVE, BREAK, FILES and a first
DEVICE loader. [DEVICE.md](DEVICE.md) records its measured INIT/residency behavior
and the remaining installed-device I/O work. Other startup directives remain open.

LASTDRIVE accepts an ASCII letter, case-insensitively, with optional spaces/tabs
and optional equals sign. The last valid setting wins. Invalid letters or trailing
non-whitespace preserve the previous setting. An invalid recognized value emits
an original GPLDOS diagnostic; PC DOS's exact diagnostic text/line numbering is
not reproduced. A final unterminated line is parsed, LF-only lines are accepted,
and Ctrl-Z ends configuration input. A carriage return ends the command and
bytes up to the next LF are discarded, matching the sampled PC DOS behavior for
CR-only input. Unknown directives and overlong lines are currently ignored.
The line buffer accepts 127 bytes; this is a current implementation bound, not a
recovered complete DOS line-length contract. REM/semicolon-prefixed lines do not
apply text that happens to contain LASTDRIVE later in the line.

The effective capacity is at least the discovered-drive count, including logical
volumes. LASTDRIVE=A with two floppies therefore reports two letters, while the
same setting with four hard-disk primary volumes reports six. LASTDRIVE=Z reports
26. Reserving letters does not mount them: selecting an unused drive leaves the
current drive unchanged and querying its current directory fails with error 15.

INT 21h AH=0Eh now returns this configured capacity and preserves incoming carry.
The list-of-lists capacity byte follows the same value. Physical block-driver
units and the DPB chain still describe discovered drives. Reserved CDS records
have zero flags and a FFFFFFFFh DPB pointer, while mounted records retain their
root path, flags and actual DPB pointer. Resident tables still preallocate 26
slots; a lower LASTDRIVE value does not yet reduce kernel memory usage.

BREAK accepts the complete words ON/OFF, case-insensitively, using the same
spaces/tabs and optional-equals grammar. The last valid setting wins; invalid
values or trailing text preserve the previous setting. The mode defaults to OFF
and is applied after the configuration read handle closes. A valid BREAK setting
and LASTDRIVE value remain independent across directives and block boundaries.
Ordered interactions with future DEVICE/INSTALL processing still need validation.

INT 21h AH=33h get/set/exchange now preserves incoming carry. The setter masks the
new value to its low bit and also returns that normalized value in DL, retaining
DH. Exchange returns the old flag in DL. Invalid subfunctions retain the existing
AL=FFh behavior without changing the mode. These results now have direct runtime
reference coverage rather than being inferred from the startup parser.

## Evidence

`tests/lastdrive.py` compares original probes on PC DOS and GPLDOS with default,
low/high, lowercase/spaced, optional-equals, duplicate, invalid, comment, EOF,
line-ending and cross-block configurations. It checks eight requested drive
numbers in both incoming carry states: complete AH=0Eh AX/carry, resulting
default drive, AH=47h carry/errors and all 16 caller-buffer bytes. Successful
AH=47h return AX is captured but excluded from that comparison because its
sampled undocumented value varies; that compatibility detail remains open.
Two mounted floppy images avoid PC DOS's single-floppy drive-swap prompt.

The test also checks promotion and reservation with four primary volumes. The
boot and secondary images remain unchanged, configuration bytes remain intact,
and FAT mirrors agree after each run. An absent-file case is distinct from an
empty file. Captures are in `build/lastdrive-results.json`, with focused missing/
empty and discovery-promotion runs in `build/lastdrive-missing-results.json` and
`build/lastdrive-promote-results.json`.

`tests/configstate.py` checks five native configurations through public DOS
interfaces: default, A: and Z: capacities with two discovered drives, and A:/Z:
settings with six discovered drives. It checks carry, the list-of-lists mounted/
capacity counts, every exposed CDS record, mounted CDS-to-DPB pointers and exact
DPB-chain termination. Both floppy configuration data and hard disks remain
unchanged. Evidence is in `build/configstate-results.json`.

`tests/configbreak.py` compares 16 BREAK configurations in both incoming carry
states. The same probe queries AX=3300h with seeded DX, installs an INT 23h handler,
queues Ctrl-C plus an ordinary key, and calls a service covered by extended break
checking. The complete query AX/DX/carry, callback count, remaining key, configured
drive capacity and redirected echo match PC DOS in all cases. Configurations
cover ON/OFF, spacing/case, optional equals, duplicate/invalid values, comments,
unterminated and CR-/LF-only input, and a cross-block BREAK/LASTDRIVE combination.
Original images, configuration data and FAT mirrors remain checked. Captures
are in `build/configbreak-results.json`.

`tests/breakmode.py` compares get/set/exchange/invalid requests using values 0, 1,
2 and FFh, with both incoming carry states. AX, complete DX, carry and subsequent
query results match in all 32 sampled requests. No redirected output is generated.
Evidence is in `build/breakmode-results.json`. Broader console Ctrl-C and BIOS
Ctrl-Break polling regressions also pass with the updated service.

The earlier LASTDRIVE return discrepancy in primary/logical-volume ordering tests
is now resolved; those tests compare the complete returned record, including
capacity. Complete CONFIG.SYS DEVICE support and INSTALL loading, FCBS/BUFFERS, DOS memory options,
SHELL/environment directives, menus and conditionals, error-policy details,
complete parsing/line limits, per-setting memory allocation and AUTOEXEC execution
remain open. This is initial startup configuration, not a completed startup or
kernel milestone.

FILES=8..255 now controls usable global handle descriptions and the public SFT
count, with the measured default of 8. Standard CON sharing and system/command
PSP references match the capacity oracle. [FILES.md](FILES.md) records storage,
parsing, high-slot I/O, exhaustion/recovery and the explicit FILES=128 development
configuration; per-setting resident memory allocation is still open.
